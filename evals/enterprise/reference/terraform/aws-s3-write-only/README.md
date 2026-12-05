# AWS S3 write-only task-policy regression

This narrowly scoped, provider-mocked fixture tests an application task's output-object permissions. It creates no cloud resources and does not validate a complete AWS workload.

The task role can put objects only below the supplied output prefix. The bucket policy separately requires the designated role to use the approved VPC endpoint, requires TLS, requires `If-None-Match: *` for direct object creation, denies writes to that prefix by other principals, and explicitly denies that role list/read/delete access, including object versions. The inline identity policy grants no read, list, or delete action. `HeadObject` is an API operation authorized by `s3:GetObject`, not a separate IAM action. This fixture intentionally supports single-request `PutObject`, not multipart upload; verify the workload's object-size contract before adoption.

The test is an IAM-document shape regression, not AWS IAM policy simulation or runtime proof. There are no credentials, provider mocks only, and the run command is `plan`; it never applies. The writer role is protected from deleting objects and versions; the fixture does not deny deletion by every possible bucket administrator, so exclusive retention against privileged principals remains an external policy invariant. A real review must also verify how the application handles duplicate keys, 409/412 responses, retries, TLS, and endpoint routing. S3 documents that enforced conditional writes restrict copy operations, and this fixture intentionally has no copy permission.

Run:

```sh
terraform init -backend=false -input=false -lockfile=readonly
terraform validate -no-color
terraform test -no-color
```

The checked-in `terraform.tfvars.example` contains synthetic inputs only.

## Primary references

- [AWS: Enforce conditional writes on S3 buckets](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes-enforce.html)
- [AWS: S3 IAM policy actions and authorization](https://docs.aws.amazon.com/AmazonS3/latest/userguide/security_iam_service-with-iam.html)
