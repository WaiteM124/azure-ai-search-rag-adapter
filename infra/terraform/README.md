# Azure AI Search Terraform

Opt-in infrastructure for this adapter. The module lives in `modules/ai_search/`. The Free F0 root example lives in `examples/free_f0/`.

## Defaults

- `enable_ai_search = false` — nothing is created, idle cost **£0**.
- `sku = "free"` — Free F0, **£0/month**, up to 50 MB and 3 indexes.
- `location = "uksouth"`.
- Semantic ranker stays off. It requires Basic or higher and cannot be set on Free F0.
- API key authentication is off (`local_authentication_enabled = false`). Prefer Managed Identity and the Search Index Data Contributor / Reader roles.

## Cost (UK South list prices)

Figures are pay-as-you-go list prices, not a quote. Azure converts USD list prices using its monthly London closing spot rate; enterprise agreements differ.

| SKU | List price | Notes |
|---|---|---|
| Free F0 | £0/month | 50 MB, 3 indexes, one free service per subscription |
| Basic | £0.0770/hour ≈ £56.21/month at 730 hours | US pricing page lists $73.73/month. Semantic ranker available |
| Semantic ranker | first 1,000 requests/month free, then £0.7625 / 1,000 queries | US pricing page lists $1 / 1,000 after the free allowance |

## Offline checks

```bash
terraform fmt -check -recursive infra/terraform
cd infra/terraform/modules/ai_search && terraform init -backend=false && terraform validate
cd infra/terraform/examples/free_f0 && terraform init -backend=false && terraform validate
```

These commands do not need Azure credentials. A real `apply` needs a subscription, a resource group, and a globally unique service name. Never commit real subscription IDs or `terraform.tfvars` with secrets.
