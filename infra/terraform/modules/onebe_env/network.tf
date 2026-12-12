# Zero-cost base VPC + subnet for Cloud Run Direct VPC Egress so API & worker reach the
# internal-only vLLM service without a billable Serverless VPC Access connector.
resource "google_compute_network" "vpc" {
  project                 = var.project_id
  name                    = "${local.prefix}-vpc"
  auto_create_subnetworks = false
  depends_on              = [google_project_service.enabled]
}

resource "google_compute_subnetwork" "run_subnet" {
  project                  = var.project_id
  name                     = "${local.prefix}-run-subnet"
  ip_cidr_range            = "10.8.0.0/24"
  region                   = var.region
  network                  = google_compute_network.vpc.id
  private_ip_google_access = true
}
