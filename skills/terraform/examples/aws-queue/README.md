# Terraform starter for an AWS work queue

Copy [main.tf](main.tf) and [tests/queue.tftest.hcl](tests/queue.tftest.hcl) into an empty directory, preserving the paths. The example gives a standard SQS queue four days of retention, a dead-letter queue fourteen days of retention, and a redrive policy after five receives. It is a small root for adapting to a workload or existing repository.

From that directory, use Terraform 1.13 or later in the supported 1.x series:

```text
terraform fmt -check -recursive
terraform init -backend=false -input=false
terraform validate
terraform test -filter=tests/queue.tftest.hcl
```

Initialization downloads the pinned AWS provider and writes local dependency files. The tests use a mocked provider and synthetic account values. They verify the planned settings and reject a FIFO-only name without cloud credentials or AWS resource creation.

When adapting this to a real root, provide the intended account ID, Region, and queue name through the accepted input path. Follow the repository's provider lock, backend, and identity conventions. Review worker processing time, access policy, and retry behavior before adopting the example's settings. Review an actual target plan before making a live change. Mock results cover the configuration and do not establish runtime delivery or redrive behavior.
