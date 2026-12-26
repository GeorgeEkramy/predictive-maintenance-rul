# Cloud deployment

The same two images (console and API) run on AWS, Azure or Google Cloud. Pick one directory.

```mermaid
flowchart LR
    user([Visitor]) --> edge["TLS load balancer<br/>+ web application firewall"]
    subgraph private["Private network"]
        subgraph replica["Replicas, autoscaled"]
            web["Console and proxy<br/>(nginx)"] --> api["API<br/>(FastAPI)"]
        end
        api --> db[("PostgreSQL")]
        api --> redis[("Redis<br/>rate limits")]
    end
    edge --> web
    api -. reads at start-up .-> vault["Secret manager"]
    replica -. logs and metrics .-> alerts["Alarms by email"]
```

| | [AWS](aws) | [Azure](azure) | [Google Cloud](gcp) |
|---|---|---|---|
| Compute | ECS Fargate | Container Apps | Cloud Run |
| TLS and load balancing | ALB + your ACM certificate | built-in ingress | built-in ingress |
| Firewall (`enable_waf`) | AWS WAF, **on** by default | Front Door Premium + private link, off | global load balancer + Cloud Armor, off |
| Database | RDS PostgreSQL | PostgreSQL Flexible Server | Cloud SQL |
| Rate-limit store | ElastiCache (TLS) | Managed Redis (TLS, private endpoint) | Memorystore (TLS, private address) |
| Secrets | Secrets Manager, own KMS key | Key Vault + managed identity | Secret Manager + service account |
| Autoscaling | CPU, memory and requests, 2 to 6 | concurrency, 2 to 6 | concurrency, 1 to 6 |
| `high_availability` | standby database and cache, NAT per zone | standby database and cache | standby database and cache |

## Security choices

- **No passwords in Terraform state.** They are generated as ephemeral values and written with write-only arguments;
  the secret manager is the only place that holds them. Raise `secrets_version` to replace them all. The exception:
  Azure and Google issue their cache keys themselves and report them back into state.
- **One public door.** Database, cache and containers have no public address. With the Azure or Google firewall on,
  the application itself cannot be reached around it.
- **Encryption** at rest, and TLS to the database and cache.
- **Logs without values.** Slow queries are reported without their parameters, which can be personal data.
- **Containers** run unprivileged; on AWS also with a read-only filesystem and no Linux capabilities.

## Checked on every pull request

| Check | What it catches |
|---|---|
| `terraform fmt`, `validate` | syntax and types |
| `terraform test` | plans and applies against a **mocked** cloud: nothing public, nothing secret in state, firewall and standby settings, refused inputs |
| [tflint](../infra/.tflint.hcl) with the AWS, Azure and Google rules | invalid sizes, deprecated and unused code |
| Trivy and Checkov | insecure settings; every skipped rule states why, next to the resource |

Run the same locally, no cloud account needed:

```bash
cd infra/aws
terraform init -backend=false && terraform test
tflint --init --config "$PWD/../.tflint.hcl" && tflint --config "$PWD/../.tflint.hcl"
trivy config . && checkov -d . --framework terraform
```

**Status:** these stacks have **not** been applied to a real account. Treat the first `apply` as untested: quotas,
regional availability and IAM permissions are only checked then.

## Deploy

Needs Terraform 1.11 or newer and a signed-in cloud CLI.

```bash
cd infra/aws                                     # or azure, gcp
cp terraform.tfvars.example terraform.tfvars     # fill it in
cp backend.hcl.example backend.hcl               # where the state lives
terraform init -backend-config=backend.hcl
terraform plan -out tf.plan
terraform apply tf.plan
```

The first administrator's password is in the secret manager; the outputs say where. The images default to the public
`ghcr.io/georgeekramy/predictive-maintenance-rul-{api,web}`; override `api_image` and `web_image` to use your own.

Extra steps with the firewall on:

- **Azure:** approve the Front Door private link once, on the container app environment (Networking, private
  endpoint connections).
- **Google Cloud:** point your domain's A record at the `load_balancer_ip` output; the certificate follows.

## Cost

These resources bill while they exist. The largest: the NAT gateway and load balancer on AWS, Front Door Premium on
Azure (about US$330 a month, hence off by default), and the database and cache everywhere. After a demo:

```bash
terraform apply -var deletion_protection=false
terraform destroy
```
