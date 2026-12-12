output "api_url" {
  value = module.onebe_staging.api_url
}

output "web_url" {
  value = module.onebe_staging.web_url
}

output "media_bucket" {
  value = module.onebe_staging.media_bucket
}

output "exports_bucket" {
  value = module.onebe_staging.exports_bucket
}

output "sql_connection_name" {
  value = module.onebe_staging.sql_connection_name
}

output "wif_provider_name" {
  value = module.onebe_staging.wif_provider_name
}

output "deployer_service_account" {
  value = module.onebe_staging.deployer_service_account
}
