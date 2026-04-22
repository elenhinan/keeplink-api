FROM python:3.11-alpine

# Set working directory
WORKDIR /app

# Install required system packages
# Alpine already includes ping, but tzdata is useful for cron logs
RUN apk add --no-cache tzdata

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy scripts and entrypoint
COPY main.py switch_scraper.py openwrt_scraper.py phpipam_updater.py entrypoint.sh ./

# Ensure entrypoint is executable
RUN chmod +x entrypoint.sh

# Ensure python logs are outputted correctly to Docker logs
ENV PYTHONUNBUFFERED=1

# Default environment variables
ENV CRON_INTERVAL="*/30 * * * *"

ENTRYPOINT ["/app/entrypoint.sh"]
