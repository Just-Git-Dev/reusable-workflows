# image-key

Available from v8.1.0, which also fixes the key format. No reusable workflow calls this action yet:
you can call it from your own workflow, but `deploy-gke-service` and `promote-image` do not look for
an image by its key.

A **composite action** that computes a **content key** for a Docker image: a short name that
depends on what a commit gives a build. Two commits that send Docker the same files, with the same
recipe, get the same key. A commit that changes a file Docker is sent, the Dockerfile, the target, a
build argument or the platforms gets a new one.

**The key describes the commit, so the build must use the commit's files and nothing else.** A file
made in the job is not in the key. For example, a job runs `npm run build` and the Dockerfile copies
`dist/`, which is not committed: a different `dist/` gives the **same** key, and a stale image is
reused. Build such files inside the Dockerfile, or build from a clean copy of the commit and let
[`exported_dir`](#comparing-an-exported-directory) check the copy.

The point is to build an image once per content, not once per commit. A commit that only touches
files the build never sees (documentation, for example) has the key of its parent, so the image
that already exists is the right one.

The action reads the **commit's tree** with `git`, never the working directory. It builds
nothing, pushes nothing and needs no credentials. It uses only Python's standard library.

```yaml
steps:
  - uses: actions/checkout@<sha> # vX
  - id: key
    uses: Just-Git-Dev/reusable-workflows/actions/image-key@v8.10.0
    with:
      context: .
      dockerfile: Dockerfile
      platforms: linux/amd64
  - name: Show the key
    shell: bash
    env:
      TAG: ${{ steps.key.outputs.tag }}
    run: echo "image tag is $TAG"
```

The step needs a checkout that holds the commit it is asked about. `fetch-depth: 1` is enough,
because only that commit's tree is read.

## Inputs and outputs

| Name | Kind | Default | Meaning |
|---|---|---|---|
| `context` | input | `.` | The build context, a directory of the repository |
| `dockerfile` | input | `Dockerfile` | The Dockerfile, **relative to the context**, as in `deploy-gke-service` today. `..` is allowed while the path stays inside the repository |
| `target` | input | empty | The Dockerfile stage to build, exactly as the build step is given it. Empty means the last stage |
| `platforms` | input | `linux/amd64` | Comma- or newline-separated list |
| `build_args` | input | empty | One `NAME=value` per line |
| `commit` | input | empty | The commit to read; empty means `HEAD` |
| `check_base` | input | `true` | Run the base-image check ([below](#the-base-image-check)). `true` or `false`, nothing else |
| `allow_unpinned_base` | input | `false` | `true` turns a base-check failure into a warning. `true` or `false`, nothing else |
| `exported_dir` | input | empty | An absolute path outside the repository. When set, its files are compared with the commit's tree ([below](#comparing-an-exported-directory)) |
| `key` | output | | The first 32 hex characters of the sha256 of the manifest |
| `tag` | output | | `k1-` followed by the key: 35 characters, and a registry tag may hold 128 |
| `files_keyed` | output | | The number of file records in the manifest |
| `files_ignored` | output | | The number of files under the context that are not keyed |
| `paths_file` | output | | A file, in the runner's temporary directory, that lists every path of the commit's tree from the repository root, separated by NUL |

Every input reaches the script through `env:`, never spliced into a shell line.

## What the key is made of

The key is the hash of a text, the **manifest**, built from the commit's tree and the recipe:

```
image-key v1
context=<context>
dockerfile=<dockerfile, from the repository root>
target=<target, or nothing>
platforms=<sorted, comma-separated>
arg <NAME>=<value>                      one per build argument, sorted by NAME
<mode> <type> <object id>\t<path>\0     one per kept entry, sorted bytewise by path
```

Records end in a NUL byte, so a file name that holds a newline cannot pass for a second record.
The first line and the `k1-` tag prefix carry the algorithm version. A change to the algorithm or
to the matcher changes the prefix, and is a major release of this repository.

Because the key is a function of the tree, these do not change it: a merge, a squash or a rebase
that leaves the same tree, and a revert (the tree comes back, so the key comes back). A file in the
working directory that is not committed does not change it either, which is why the build must not
be sent one.

### Which files are kept

Docker is sent the context minus what the **ignore file** excludes. The key covers exactly that.
There is **no separate list of files to skip**: a file that the build is sent changes the key, and
the only way to take a file out of the key is to take it out of the build, in the ignore file.

This is deliberate. A skip list kept apart from the ignore file could name a file the image
does contain, and the old image would then be reused with stale content, with no sign of it. A
file that the ignore file excludes cannot be in the image at all.

What is not guaranteed: a file reached through a directory copy (`COPY . .`) or a glob embed can
be excluded and the build stays green, with that file missing from the image. Tests that run on
the full checkout pass. Review a change to the ignore file as you would review code.

A repository with no ignore file keys every file under the context.

### Which ignore file

`<dockerfile>.dockerignore`, beside the Dockerfile, when it exists at the commit; otherwise
`<context>/.dockerignore`. The two are **never merged**. An empty first one while the second
exists is refused, because it would silently switch the second one off.

### Always keyed, even when excluded

- the Dockerfile and the ignore file in use;
- every `.gitattributes` and `.gitmodules` under the context **or in a parent directory of it**,
  written `../x` in the manifest, because a rule at the repository root can change the bytes of a
  file under the context;
- every submodule under the context, when the ignore file has a `!` line. Git shows a submodule as
  one entry, so the action cannot see whether such a line sends a file inside it. The cost is an
  unneeded build now and then; leaving it out could reuse a stale image.

### Modes, links, submodules, directories

| Case | What the key does |
|---|---|
| File mode | `100644` to `100755` changes the key, because `COPY` carries the executable bit |
| Symbolic link | Keyed by mode `120000` and the link text. The link is never followed |
| Submodule | Treated as a directory and keyed by the commit it pins. The checkout of a submodule is not needed. Whether the job checks submodules out is **not** in the key: switching it on later keeps the key while the files sent change |
| LFS | The pointer file is keyed, not the file it points to. Whether the job downloads LFS files is **not** in the key either |
| Directory | See below |
| Rename | The old path leaves and the new path arrives, so the key changes |

**Directories are keyed.** A pattern such as `docs/**` excludes what is inside `docs` but not
`docs` itself, so Docker sends an empty `docs/`. The manifest therefore holds one record, written
`040000 tree -\t<path>\0`, for every directory Docker is sent that has no kept file, link or
submodule below it. Without it, adding or
removing the last file of a directory would leave the key unchanged while the image gained or lost
a directory.

### The recipe

- **`build_args`**: one per line, trimmed, blank lines skipped. These are refused: a line without
  `=`, a name that appears twice, and a `"` at the start of a line or right after a comma. The
  first two already work without a content key; the third is added so that a quoted list cannot
  be read two ways. Every argument is in the key, so `VERSION=<commit sha>` gives every commit a
  key of its own. The action warns when a value holds the commit sha, or seven or more of its
  first characters. The warning names the argument and never prints its value.
- **`target`**: kept as written, and refused when it holds a control character. Pass it whenever the
  build step has one: without it, two stages of one Dockerfile get the same key.
- **Named build contexts** (`build-contexts`) are **not** covered. Do not use the key for a build
  that has them.
- **`platforms`**: split on commas and newlines, trimmed, de-duplicated and sorted. An empty list
  is refused.
- **Build secrets** are not an input and are never hashed or printed. Their values must not end
  up in a public tag.
- **`context`** is refused when it is missing from the commit, is a file, a symbolic link or a
  submodule, is a URL, or holds a control character.
- The base image, packages installed or files downloaded during the build, and the builder are **not** in the key. The
  [base-image check](#the-base-image-check) below is how the base image is kept honest.

## The ignore file

The matcher is a port of the walk Docker itself makes, and the action refuses what it cannot
port exactly.

**How Docker matches.** Docker walks the tree from the top. A directory's result is carried down
to what is inside it, and a child is not tested again against a line that its parent skipped. For
example, with the lines

```
*
!app/config
app
```

Docker sends `app/config`, so the key covers it. A rule of "a pattern that matches a file or any
parent directory excludes it, and the last matching line wins" would drop `app/config`, and the
image could then be reused after that file changed.

**A second rule.** Docker opens the files it was sent with a different, simpler rule: the one
just quoted. Where the two rules disagree on a file, that file can arrive **empty** in a build that
stays green. The action therefore **refuses** an ignore file where they disagree on any regular
file under the context, in either direction, and names the first one. Directories and links are not
opened, so they are not part of this check. Files **inside a submodule** are not checked either,
because the commit's tree does not list them.

**Accepted:** plain names, `*`, `**`, `?`, `!` lines and `#` comments. Letter case counts. Lines
end at a line feed, and a carriage return before it is dropped.

**Refused**, with the line number: a character class (`[`), a backslash escape, a lone `]`, a bare
`!`, a control character inside a pattern (Docker fails the build on both), and a wildcard in the
same pattern as `{n}` or `{n,m}`, which cannot be matched exactly as Docker does.

**A known limit.** A Dockerfile that names its own frontend with `# syntax=` may read the ignore
file differently from the default one. Only the default frontend is tested.

## The base-image check

With `check_base: true` (the default) the action fails when a Dockerfile refers to an image that
is not pinned by digest (`@sha256:` and 64 hex digits):

- in `FROM`, `COPY --from=<image>`, and `RUN --mount=...,from=<image>`, the last two also after
  `ONBUILD`;
- in the `# syntax=` line, in the other forms Docker accepts for it (`// syntax=`, a JSON `"syntax"`
  key, and any of them after a `#!` line), and in a `BUILDKIT_SYNTAX` build argument.

Not counted: stage names, `scratch`, and a number in `COPY --from`. A `FROM` sees only the stages above
it. The text of a heredoc is not read. `# escape=` is honoured. A reference built from an `ARG` is
counted as unpinned, because its value is not in the file. One error lists every reference found.

Lines, quotes, flags and heredocs are read with rules ported from BuildKit v0.35.2's parser. Two
things are refused whatever `allow_unpinned_base` says, because what follows them could be misread:

- a heredoc that never ends (Docker fails the build on it too). Shell arithmetic such as
  `$((1 << 4))` can look like one, to Docker as well; quote it;
- on a line with `<<`, a `${...}` that is unfinished or holds another `${...}`. Docker may accept
  such a line; move the `${...}` to another one.

The check never changes the key: the same commit gives the same key with the check on or off.
`allow_unpinned_base: true` is for a repository that is not ready to pin: the failure becomes a
warning on every run.

The check does not cover **packages installed during the build** (`apk add`, `apt-get install`) or
**remote files** (`ADD https://...`, `ADD <git repository>`, a `curl` in a `RUN`).
They are refreshed only when the image is rebuilt, which happens when a keyed file changes, a
base-image bump included.

### Keeping the digests current

Pinning by digest only helps if the digests are bumped. A bot can open the bump as an ordinary
pull request, which then changes the key.

GitHub's Dependabot has a `docker` package ecosystem that looks for a Dockerfile in a directory
you name ([supported ecosystems](https://docs.github.com/en/code-security/dependabot/ecosystems-supported-by-dependabot/supported-ecosystems-and-repositories),
[configuration options](https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference)).
Those pages, read on 2026-12-16, do not say whether it rewrites an image that is pinned by digest
in `FROM`, nor whether it reads `COPY --from` or `# syntax=` lines. This page therefore does not
promise it. The first pull request a repository gets from the bot settles it, and the answer
belongs here when it is known.

## Comparing an exported directory

When a build uses a copy of the commit's files instead of the workspace, `exported_dir` lets the
action check that the copy has the commit's files: none added, none left out. It does not prove that
the bytes inside them are the commit's.

- It must be an absolute path **outside the repository**. It is not held to the rule that a
  path must stay inside the repository.
- The **whole** commit tree, kept or not, is compared with the whole directory, by path,
  type, executable bit and link text, without following links. A submodule is an empty directory. Any other empty directory is
  extra. **Content is not compared.**
- An extra or a missing path fails the run and is named.

There is no `.git` in such a copy, so a Dockerfile that runs `git` during the build fails.

## Fails closed

Every refusal is **one** `::error::` line that says what to change, exit status 1, and **no
output written**. A message escapes `%`, carriage return and line feed. The refusals:

- an ignore file with a refused pattern, or one where Docker's two rules disagree;
- an empty `<dockerfile>.dockerignore` while `<context>/.dockerignore` exists;
- a Dockerfile or an ignore file that is a symbolic link or a submodule, because the key would not see its
  text;
- a `commit` that is not in the checkout;
- a missing Dockerfile, an absolute one, or a path that leaves the repository;
- a refused `context`, `target`, `platforms` or `build_args`, as listed above;
- with `check_base` on, a Dockerfile whose instructions cannot be told apart, or whose `escape`
  directive is neither `\` nor a backtick;
- `check_base` or `allow_unpinned_base` that is not exactly `true` or `false`;
- an `exported_dir` that is relative, inside the repository or not a directory;
- an unpinned base image, when `check_base` is on and `allow_unpinned_base` is off;
- an `exported_dir` that does not match the commit's tree.

## What is tested

- `tests/test_image_key.py` runs the key, the matcher, the refusals and the base check against
  throwaway git repositories. It needs no Docker.
- `tests/dockerignore_parity.py` is the judge of the matcher. It builds `FROM scratch` with
  `COPY . /` through Buildx for a corpus of ignore files and trees, lists what Docker really
  sent, and requires the matcher's list to be the same. It runs only in CI, in the `buildx-live`
  job.

The matcher is ported from the source of BuildKit v0.35.2 and the versions of `fsutil` and
`patternmatcher` it pins. The comparison runs against the current stable BuildKit on every CI run,
so a change in Docker's behaviour on any case of the corpus turns that job red.

The base-image check has no such job. On 2026-12-16 it was compared once with the BuildKit v0.35.2
parser on 1.2 million random Dockerfiles, and no unpinned image passed that the parser saw. A later
BuildKit may read a Dockerfile differently.
