#!/bin/sh

# Default to running every 30 minutes if CRON_INTERVAL is not provided
CRON_INTERVAL=${CRON_INTERVAL:-"*/30 * * * *"}

echo "Starting Switch Scraper container..."

if [ "$1" = "run" ]; then
    echo "Manual execution requested. Running immediately..."
    python /app/main.py
    exit 0
fi

echo "Setting up cron schedule: $CRON_INTERVAL"

# Add the cron job to run the Python script.
# Redirecting output to /proc/1/fd/1 ensures `docker logs` captures the python output.
echo "$CRON_INTERVAL python /app/main.py > /proc/1/fd/1 2>&1" > /etc/crontabs/root

echo "Starting cron daemon..."
# Run the cron daemon in the foreground
exec crond -f -l 2
