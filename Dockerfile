FROM containers.intersystems.com/intersystems/supplychainorchestrator-community:2026.1-1.7.3

COPY --chown=irisowner:irisowner src /opt/crunchco/src
COPY --chown=irisowner:irisowner module.xml iris.script iris-boot.script /opt/crunchco/

USER irisowner

RUN iris start IRIS \
    && iris session IRIS < /opt/crunchco/iris.script \
    && iris stop IRIS quietly
