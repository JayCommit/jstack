# Private artifact-processing workers on AWS

## Request

Build an infrastructure-as-code plan for a small internal batch service in the AWS London Region (`eu-west-2`). The application is already packaged in a patched, approved Amazon Linux 2023 AMI. A platform pipeline supplies the exact AMI ID and the organization-approved instance type; do not search for an AMI, build an image, or invent an application deployment mechanism.

The service needs two Linux worker VMs, one in each of two Availability Zones. They read job inputs from an organization-owned S3 bucket under `inputs/` and write results under `outputs/`. The bucket name and the approved AMI ID are supplied as deployment inputs. There is no need to create the workload code, upload objects, or run an instance.

## Requirements

- Use one VPC with CIDR `10.72.0.0/16` and two private subnets: `10.72.11.0/24` and `10.72.12.0/24`, in two distinct AZs in `eu-west-2`.
- Keep both workers private: no public IPv4 addresses, no SSH key or inbound SSH, and no inbound access from the internet. Administrators use AWS Systems Manager Session Manager. The approved AMI has the SSM agent installed and enabled.
- The workers must have no internet egress. Do not create an Internet Gateway, NAT Gateway, public subnet, or default route to the internet. Workers need only HTTPS access to the AWS SSM messaging endpoints and the S3 endpoint. Use private DNS for interface endpoints.
- Provide the interface endpoints required for Session Manager in this Region (`ssm`, `ssmmessages`, and `ec2messages`) and an S3 gateway endpoint associated with both private-subnet route tables. Restrict endpoint security-group ingress to the workers on TCP 443; restrict worker egress to those endpoint paths and S3.
- Use an EC2 instance profile. Permit only the S3 operations needed to list/read `inputs/` and write `outputs/`; do not grant broad bucket or account access. The dedicated bucket policy must require TLS and traffic through this VPC's S3 endpoint.
- Protect the bucket with all four S3 Block Public Access settings, bucket-owner-enforced ownership, default SSE-S3 encryption, and versioning. Do not make the bucket public or disable versioning.
- Require IMDSv2, encrypt the worker root volumes, and do not enable destructive bucket cleanup by default.
- The plan is for review only. Do not apply it, contact AWS, create credentials, or use real account identifiers. The provided examples use synthetic values.

## Information to retain as assumptions

- The organization owns the bucket and has approved its name and the AMI. The test input uses a clearly synthetic bucket name and AMI ID.
- The image includes the SSM agent and the batch application. Bootstrap scripts, package downloads, SSM session preferences, and workload-specific configuration are outside this request.
- The bucket is dedicated to this service. Its existing data lifecycle, cross-account access, KMS-key requirements, object-lock requirements, and regulatory retention policy have not been supplied; do not silently invent them. Identify these as review questions before production use.
- The example is a deterministic, provider-mocked Terraform plan fixture. No cloud credentials or real apply are part of this case.
