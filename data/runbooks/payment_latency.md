# High Latency on Payment Webhook Worker

## Symptoms
- Webhook queue backlog growing above 5000 messages
- Processing time jumps from 200ms to 4+ seconds

## Root Cause
External payment gateway API throttling or retry storm without exponential backoff.

## Fix Steps
1. Check external gateway status page and HTTP 429 rate limit metrics.
2. Pause non-critical batch retries for 15 minutes.
3. Confirm exponential backoff jitter is enabled in worker config.