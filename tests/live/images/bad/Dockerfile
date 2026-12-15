# The "broken" test image: its command is `false`, so the container exits at once, never creates /ready and
# never passes the readiness probe (CrashLoopBackOff). BASE is the digest-pinned busybox, as for the good image.
ARG BASE
FROM ${BASE}
CMD ["false"]
