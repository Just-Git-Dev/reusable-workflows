# The "healthy" test image: becomes ready (the Deployment's readiness probe is `test -f /ready`) and stays up.
# BASE is passed by tests/live/roll_k8s_live.sh and holds the digest-pinned busybox ($RW_BUSYBOX, set by the
# `install pinned busybox image` step of ci.yml), so the pin lives in one place.
ARG BASE
FROM ${BASE}
CMD ["sh", "-c", "touch /ready && exec sleep 2000000"]
