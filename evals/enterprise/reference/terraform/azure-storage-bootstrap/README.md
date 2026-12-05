# Azure Queue/Blob ARM-bootstrap regression

This fixture checks a narrowly scoped Azure storage bootstrap contract: an AzureRM-managed StorageV2 account, ARM-managed Queue and private Blob container resources, resource-scoped data-role assignments, and separate existing workload/Private Endpoint subnet inputs. It is not a full workload and does not prove an application can connect or process data.

The queue and container are declared as explicit Azure Resource Manager child resources via pinned AzAPI. The roles use full ARM role-definition resource IDs and scope assignments to each exact child resource ID; the application identity IDs are inputs, not credentials. The queue worker gets **Storage Queue Data Message Processor**, which can peek, receive, and delete messages but does not administer the queue; a sender should use a separate Storage Queue Data Message Sender assignment. Blob access is read-only. Storage disables public network access and shared keys, enforces TLS 1.2, denies nested public access, and places separate Blob/Queue Private Endpoints in the supplied Private Endpoint subnet. Private DNS zones and VNet links are included so the private DNS path is represented. `app_subnet_id` is an explicit typed handoff output for the application module; it is not used as a Private Endpoint subnet.

Before real use, confirm region/SKU policy, subnet policies and capacity, existing resource ownership, DNS resolution from the actual app subnet, identity consent and exact data actions, storage redundancy requirements, and the organization's role-assignment boundary. The Queue Data Contributor role is broader than sender-only or receiver-only; choose a narrower approved custom role when the application needs less. This plan-only mock test never authenticates to Azure, calls cloud APIs, or applies resources.

Run:

```sh
terraform init -backend=false -input=false -lockfile=readonly
terraform validate -no-color
terraform test -no-color
```

`terraform.tfvars.example` uses placeholder ARM IDs and principal IDs only. Do not replace them with production identifiers in this test fixture.

## Primary references

- [Microsoft: Queue resource ARM schema/API 2022-09-01](https://learn.microsoft.com/en-us/azure/templates/microsoft.storage/2022-09-01/storageaccounts/queueservices/queues)
- [Microsoft: Blob container ARM schema/API 2022-09-01](https://learn.microsoft.com/en-us/azure/templates/microsoft.storage/2022-09-01/storageaccounts/blobservices/containers)
- [Microsoft: Azure built-in Storage roles and role-definition IDs](https://learn.microsoft.com/en-us/azure/role-based-access-control/built-in-roles/storage)
- [Terraform Registry: AzureRM role assignment 4.9.0](https://registry.terraform.io/providers/hashicorp/azurerm/4.9.0/docs/resources/role_assignment)
- [Terraform Registry: AzAPI resource](https://registry.terraform.io/providers/Azure/azapi/2.5.0/docs/resources/resource)
