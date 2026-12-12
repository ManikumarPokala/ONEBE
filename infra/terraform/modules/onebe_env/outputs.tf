output "api_url" {
  value = google_cloud_run_v2_service.api.uri
}

output "web_url" {
  value = google_cloud_run_v2_service.web.uri
}

output "vllm_url" {
  value = google_cloud_run_v2_service.vllm.uri
}

output "media_bucket" {
  value = google_storage_bucket.media.name
}

output "exports_bucket" {
  value = google_storage_bucket.exports.name
}

output "weights_bucket" {
  value = google_storage_bucket.weights.name
}

output "sql_connection_name" {
  value = google_sql_database_instance.postgres.connection_name
}

output "artifact_registry_repo" {
  value = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.images.repository_id}"
}

output "wif_provider_name" {
  value = google_iam_workload_identity_pool_provider.github.name
}

output "deployer_service_account" {
  value = google_service_account.deployer.email
}

output "batch_spot_job_spec" {
  description = "Rendered on-demand Cloud Batch Spot JSON spec for batch media rendering."
  value       = local.batch_spot_job_spec
}
