# VM gratuite (Oracle Always Free ARM). Les identifiants viennent de variables
# d'environnement TF_VAR_* : jamais dans le dépôt.
terraform { required_version = ">= 1.6" }

variable "tenancy_ocid" {}
variable "user_ocid" {}
variable "fingerprint" {}
variable "private_key_path" {}
variable "region" { default = "eu-marseille-1" }
variable "compartment_ocid" {}

provider "oci" {
  tenancy_ocid     = var.tenancy_ocid
  user_ocid        = var.user_ocid
  fingerprint      = var.fingerprint
  private_key_path = var.private_key_path
  region           = var.region
}

# Instance A1.Flex 4 vCPU / 24 Go : Always Free, largement suffisant pour la stack.
resource "oci_core_instance" "smartdesk" {
  availability_domain = data.oci_identity_availability_domains.ads.availability_domains[0].name
  compartment_id      = var.compartment_ocid
  shape               = "VM.Standard.A1.Flex"
  shape_config { ocpus = 4  memory_in_gbs = 24 }
  display_name = "smartdesk"
  # Renseigner image_id / subnet_id selon votre tenancy (voir docs/runbooks/cloud.md).
}

data "oci_identity_availability_domains" "ads" { compartment_id = var.compartment_ocid }
