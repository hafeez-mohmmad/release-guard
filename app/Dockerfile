# Stage 1: install the libraries into a separate folder
FROM python:3.13-slim AS build
COPY requirements.txt .
# pip is only needed to install, so remove it from the venv afterwards
RUN python -m venv /venv \
    && /venv/bin/pip install --no-cache-dir -r requirements.txt \
    && /venv/bin/pip uninstall -y pip

# Stage 2: the small final image, with only what the app needs
FROM python:3.13-slim
WORKDIR /app
COPY --from=build /venv /venv
COPY main.py .

# Remove the base image's pip, then create a normal (non-root) user
RUN pip uninstall -y pip \
    && useradd --uid 10001 --no-create-home appuser
USER 10001

EXPOSE 8000
CMD ["/venv/bin/uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]