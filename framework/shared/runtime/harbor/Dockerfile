FROM prophetquant/science:v05
COPY fs/ /
COPY submission-contract.json /run/submission-contract.json
ENV PYTHONPATH=/opt/task:/app/tools QF_SUBMISSION_CONTRACT=/run/submission-contract.json
WORKDIR /app
