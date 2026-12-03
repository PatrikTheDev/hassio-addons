FROM ghcr.io/home-assistant/base-debian:bookworm-2026.06.0

ARG BUILD_VERSION
ARG BUILD_ARCH

ENV LANG=C.UTF-8
RUN apt-get update && apt-get install -y --no-install-recommends \
		libglib2.0-0 \
		xz-utils \
		libasound2 \
		libftdi1-2 \
		libsystemd0 \
		shared-mime-info \
		curl \
		v4l-utils \
	&& rm -rf /var/lib/apt/lists/*
COPY run.sh /
COPY download-hyperhdr.sh /usr/local/bin/
RUN chmod a+x /run.sh /usr/local/bin/download-hyperhdr.sh

# Download and install HyperHDR using robust download script
RUN echo "Installing HyperHDR ${BUILD_VERSION} for ${BUILD_ARCH}..." && \
    /usr/local/bin/download-hyperhdr.sh "${BUILD_VERSION}" "${BUILD_ARCH}" /usr && \
    \
    # Final verification
    if [ -f /usr/bin/hyperhdr ]; then \
        echo "HyperHDR installation verified successfully"; \
        /usr/bin/hyperhdr --version; \
    else \
        echo "ERROR: HyperHDR daemon not found after installation" >&2; \
        echo "Searching for hyperhdr binaries..." && \
        find /usr -name "*hyperhdr*" -type f 2>/dev/null || true; \
        exit 1; \
    fi && \
    ldd_output="$(ldd /usr/bin/hyperhdr)" && \
    printf '%s\n' "$ldd_output" && \
    ! printf '%s\n' "$ldd_output" | grep -F "not found"

VOLUME /config
EXPOSE 8090 8092 19400 19444 19445
CMD [ "/run.sh" ]
