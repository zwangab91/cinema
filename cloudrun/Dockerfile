# The Cloud Run job that runs the studio site's asks and picks (docs/CLOUD_RUN.md): studio/webapp/job.py, which runs
# `python -m studio.webapp apply` for one film. scripts/setup_cloud_run.sh builds it with Cloud Build from a commit of
# the repository, from the repository's root:
#
#   DOCKER_BUILDKIT=1 docker build -f cloudrun/Dockerfile --build-arg COMMIT=<sha> .
#
# (BuildKit reads cloudrun/Dockerfile.dockerignore beside it.) About 4 GB with LISTEN=1, most of it the two listening
# models and PyTorch; a little under 1 GB with LISTEN=0.
FROM python:3.12-slim

# ffmpeg and ffprobe: studio.edit, studio.mix and the journal's checks of what a provider sent back.
# git: the commit a saved version records (store.run_commit asks git; the image keeps the clone's .git).
RUN apt-get update -q && apt-get install -y -q --no-install-recommends ffmpeg git \
    && rm -rf /var/lib/apt/lists/*

# What the runner's steps import: studio.edit (OpenCV, NumPy; Pillow for the titles), studio.mix and studio.foley
# (SciPy, soundfile), studio.journal (Pillow). huggingface_hub: studio.fetch, below.
RUN pip install --no-cache-dir numpy scipy soundfile opencv-python-headless pillow huggingface_hub

# LISTEN=1 (the default): what checks new takes by listening to them, studio.voicecheck (Whisper, pypinyin) and
# studio.score pick (CLAP), on the CPU. With LISTEN=0 a run that makes speech or music stops before those steps
# ("render failed at studio.voicecheck"), with its new takes saved; pictures run all the way.
ARG LISTEN=1
RUN if [ "$LISTEN" = 1 ]; then \
      pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch \
      && pip install --no-cache-dir transformers pypinyin; \
    fi

# The fonts (titles), the field recordings (the mix's foley) and, with LISTEN=1, the two listening models, fetched
# once into the image (python -m studio.fetch; nothing is downloaded while a run goes)
ENV CINEMA_MODELS=/opt/cinema/models
WORKDIR /app
COPY studio/__init__.py studio/fetch.py studio/samples.py /app/studio/
RUN HF_HOME=/tmp/hf python -m studio.fetch fonts samples \
      $(if [ "$LISTEN" = 1 ]; then echo whisper-turbo clap-music; fi) \
    && rm -rf /tmp/hf /app/studio
ENV HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1

COPY . .
ARG COMMIT=""
ENV CINEMA_COMMIT=$COMMIT PYTHONDONTWRITEBYTECODE=1
# Fail the build, not a run, if a step's imports or ffmpeg are missing
RUN python -c "import studio.webapp.job, studio.produce, studio.voicecheck, studio.score, studio.timeline, \
studio.mix, studio.edit" && ffmpeg -version >/dev/null && ffprobe -version >/dev/null \
    && if [ "$LISTEN" = 1 ]; then python -c "import torch, transformers, pypinyin"; fi \
    && find /app -name __pycache__ -prune -exec rm -rf {} +

# Only the entry point is fixed: a run's inputs come as environment overrides (studio/webapp/cloudrun.py). -E: no
# PYTHON* variable from an override changes what Python loads; -u: lines reach Cloud Logging as they are printed.
ENTRYPOINT ["python", "-E", "-u", "-m", "studio.webapp.job"]
