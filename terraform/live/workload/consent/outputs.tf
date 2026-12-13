# Shown after "terraform apply". The tools find these names on their own; they are printed so
# that you can see what was created.

output "api_endpoint" {
  description = "Address of the consent API (signed requests only)"
  value       = module.consent_service.api_endpoint
}

output "notices_bucket" {
  description = "Locked bucket with the published notices"
  value       = module.consent_service.notices_bucket
}

output "records_bucket" {
  description = "Locked bucket with the copy of every consent record"
  value       = module.consent_service.records_bucket
}

output "ledger_table" {
  description = "Consent ledger"
  value       = module.consent_service.ledger_table
}

output "event_bus" {
  description = "Release 5: the bus on which each withdrawal is announced"
  value       = module.consent_service.event_bus
}

output "stop_queue" {
  description = "Release 5: the queue the stop worker takes withdrawals from"
  value       = module.consent_service.stop_queue
}

output "failed_queue" {
  description = "Release 5: where a withdrawal waits after three failed tries"
  value       = module.consent_service.failed_queue
}
