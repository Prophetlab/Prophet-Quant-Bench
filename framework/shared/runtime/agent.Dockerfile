FROM prophetquant/science:v05
COPY binaries/ /usr/local/bin/
RUN chmod 0755 /usr/local/bin/claude /usr/local/bin/codex /usr/local/bin/rg && claude --version && codex --version
