output "search_endpoint" {
  description = "Search service endpoint when enable_ai_search is true."
  value       = module.ai_search.endpoint
}

output "estimated_monthly_cost_gbp" {
  description = "Free F0 list-price estimate: £0/month."
  value       = module.ai_search.estimated_monthly_cost_gbp
}
