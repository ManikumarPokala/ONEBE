output "api_url" {
  value = module.onebe_production.api_url
}

output "web_url" {
  value = module.onebe_production.web_url
}

output "media_bucket" {
  value = module.onebe_production.media_bucket
}

output "exports_bucket" {
  value = module.onebe_production.exports_bucket
}

output "sql_connection_name" {
  value = module.onebe_production.sql_connection_name
}

output "wif_provider_name" {
  value = module.onebe_production.wif_provider_name
}

output "deployer_service_account" {
  value = module.onebe_production.deployer_service_account
}
