# On-demand Cloud Batch Spot VM job payload template (ADR 0007, ADR 0009).
# Exported as a rendered JSON job definition rather than a long-lived VM so zero compute
# cost is incurred until explicitly submitted via `gcloud batch jobs submit`.
locals {
  batch_spot_job_spec = templatefile("${path.module}/templates/batch-spot-render.json.tftpl", {
    environment     = var.environment
    media_image     = var.media_image
    media_bucket    = google_storage_bucket.media.name
    service_account = google_service_account.media.email
  })
}
