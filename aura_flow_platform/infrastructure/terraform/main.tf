# main.tf

# 1. Enable Required APIs
resource "google_project_service" "apis" {
  for_each = toset([
    "aiplatform.googleapis.com", # Vertex AI (Veo/Gemini)
    "run.googleapis.com",        # Cloud Run
    "storage.googleapis.com",    # GCS
    "sqladmin.googleapis.com",   # Cloud SQL
    "artifactregistry.googleapis.com"
  ])
  service            = each.key
  disable_on_destroy = false
}

# 2. Storage Bucket for Video Assets
resource "google_storage_bucket" "asset_bucket" {
  name          = "${var.project_id}-aura-assets"
  location      = var.region
  force_destroy = true # For dev only
  
  uniform_bucket_level_access = true
  
  cors {
    origin          = ["*"]
    method          = ["GET", "HEAD", "PUT", "POST"]
    response_header = ["*"]
    max_age_seconds = 3600
  }

  # Rule 1: Delete temporary segments after 24 hours
  lifecycle_rule {
    condition {
      age = 1
      matches_prefix = ["temp/", "segments/", "checkpoints/"]
    }
    action {
      type = "Delete"
    }
  }

  # Rule 2: Move Final Videos to cheaper storage (Nearline) after 30 days
  lifecycle_rule {
    condition {
      age = 30
      matches_prefix = ["projects/final/"]
    }
    action {
      type = "SetStorageClass"
      storage_class = "NEARLINE"
    }
  }

  depends_on = [google_project_service.apis]
}

# 3. Artifact Registry (For Docker Images)
resource "google_artifact_registry_repository" "repo" {
  location      = var.region
  repository_id = "aura-flow-repo"
  description   = "Docker repository for Aura Flow Platform"
  format        = "DOCKER"
  depends_on    = [google_project_service.apis]
}

# 4. Service Account for the Backend
resource "google_service_account" "backend_sa" {
  account_id   = "aura-backend-sa"
  display_name = "Aura Flow Backend Service Account"
}

# IAM Bindings (Minimal Privilege)
resource "google_project_iam_member" "ai_user" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.backend_sa.email}"
}

resource "google_storage_bucket_iam_member" "bucket_admin" {
  bucket = google_storage_bucket.asset_bucket.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.backend_sa.email}"
}

# 5. Pub/Sub Topic for Video Generation Jobs
resource "google_pubsub_topic" "video_jobs" {
  name = "video-generation-jobs"
}

# 6. Push Subscription (Triggers the Worker)
# In a real deploy, endpoint is the URL of your Cloud Run service + /api/v1/events/worker
resource "google_pubsub_subscription" "video_jobs_sub" {
  name  = "video-generation-jobs-sub"
  topic = google_pubsub_topic.video_jobs.name

  push_config {
    push_endpoint = "${var.service_url}/api/v1/events/worker"
    
    # Security: Ensure only Pub/Sub can call this endpoint
    oidc_token {
      service_account_email = google_service_account.backend_sa.email
    }
  }
  
  # Retry Policy: If Veo fails transiently, retry
  retry_policy {
    minimum_backoff = "10s"
    maximum_backoff = "600s" # 10 minutes
  }
}

# 7. Secret Manager Service
resource "google_project_service" "secretmanager" {
  service = "secretmanager.googleapis.com"
}

# 8. Define the Database Password Secret
resource "google_secret_manager_secret" "db_password" {
  secret_id = "aura-db-password"
  replication {
    auto {}
  }
  depends_on = [google_project_service.secretmanager]
}

# 9. Grant Backend Access to Secrets
resource "google_secret_manager_secret_iam_member" "secret_access" {
  secret_id = google_secret_manager_secret.db_password.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.backend_sa.email}"
}

# 10. Dead Letter Topic
resource "google_pubsub_topic" "dead_letter" {
  name = "video-jobs-dlq"
}

resource "google_pubsub_subscription" "dead_letter_sub" {
  name  = "video-jobs-dlq-sub"
  topic = google_pubsub_topic.dead_letter.name
  # No push config - we pull this manually to debug
}

# Update the Main Subscription to use DLQ
resource "google_pubsub_subscription" "video_jobs_sub" {
  name  = "video-generation-jobs-sub"
  topic = google_pubsub_topic.video_jobs.name

  push_config {
    push_endpoint = "${var.service_url}/api/v1/events/worker"
    oidc_token {
      service_account_email = google_service_account.backend_sa.email
    }
  }
  
  # Retry Policy
  retry_policy {
    minimum_backoff = "10s"
    maximum_backoff = "300s" 
  }

  # Dead Letter Policy
  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.dead_letter.id
    max_delivery_attempts = 5 # Give up after 5 tries
  }
}

# Cloud Run Service Definition
resource "google_cloud_run_v2_service" "aura_backend" {
  name     = "aura-flow-backend"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    scaling {
      # SCALING OPTIMIZATION
      max_instance_count = 100
      min_instance_count = 0   # Scale to zero to save money
    }

    containers {
      image = "us-central1-docker.pkg.dev/${var.project_id}/aura-flow-repo/backend:latest"
      
      resources {
        limits = {
          cpu    = "4000m"  # 4 vCPUs (FFmpeg needs power)
          memory = "8Gi"    # 8GB RAM (Video buffers)
        }
      }

      # ENV VARS via Secret Manager (Phase 1 Optimization)
      env {
        name = "DATABASE_URL"
        value_source {
            secret_key_ref {
                secret = google_secret_manager_secret.db_password.secret_id
                version = "latest"
            }
        }
      }
    }
    
    # CONCURRENCY OPTIMIZATION
    # Critical: Only allow 1 concurrent request per instance.
    # Because one video render consumes 100% CPU.
    max_instance_request_concurrency = 1 
    
    # TIMEOUT OPTIMIZATION
    # Allow jobs to run for up to 60 minutes
    timeout = "3600s"
  }
}