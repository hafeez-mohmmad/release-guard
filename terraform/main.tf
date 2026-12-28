terraform {
  required_version = ">= 1.10"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
  backend "s3" {
    key          = "release-guard.tfstate"
    region       = "ap-south-1"
    use_lockfile = true
  }
}

variable "region" { default = "ap-northeast-1" }
variable "my_ip" { type = string }
variable "k8s_version" { type = string }

provider "aws" {
  region = var.region
  default_tags { tags = { Project = "release-guard" } }
}

data "aws_availability_zones" "az" { state = "available" }
data "aws_ec2_managed_prefix_list" "eic" {
  name = "com.amazonaws.${var.region}.ec2-instance-connect"
}
data "aws_ssm_parameter" "ubuntu" {
  name = "/aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id"
}

module "vpc" {
  source             = "terraform-aws-modules/vpc/aws"
  version            = "~> 5.0"
  name               = "release-guard"
  cidr               = "10.0.0.0/16"
  azs                = slice(data.aws_availability_zones.az.names, 0, 2)
  public_subnets     = ["10.0.1.0/24", "10.0.2.0/24"]
  private_subnets    = ["10.0.11.0/24", "10.0.12.0/24"]
  enable_nat_gateway = true
  single_nat_gateway = true
}

resource "aws_security_group" "tools" {
  name   = "release-guard-tools"
  vpc_id = module.vpc.vpc_id

  dynamic "ingress" {
    for_each = [8080, 9000, 8500, 3000]
    content {
      from_port   = ingress.value
      to_port     = ingress.value
      protocol    = "tcp"
      cidr_blocks = [var.my_ip]
    }
  }
  ingress {
    from_port       = 22
    to_port         = 22
    protocol        = "tcp"
    prefix_list_ids = [data.aws_ec2_managed_prefix_list.eic.id]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_iam_role" "tools" {
  name = "release-guard-tools"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "ec2.amazonaws.com" } }]
  })
}
resource "aws_iam_role_policy_attachment" "ecr" {
  role       = aws_iam_role.tools.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonEC2ContainerRegistryPowerUser"
}
resource "aws_iam_role_policy" "extra" {
  role = aws_iam_role.tools.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = "eks:DescribeCluster", Resource = "*" },
      { Effect = "Allow", Action = "bedrock:InvokeModel", Resource = "arn:aws:bedrock:*::foundation-model/openai.gpt-oss-20b-1:0" }
    ]
  })
}
resource "aws_iam_instance_profile" "tools" {
  name = "release-guard-tools"
  role = aws_iam_role.tools.name
}

resource "aws_instance" "tools" {
  ami                    = data.aws_ssm_parameter.ubuntu.value
  instance_type          = "t3.large"
  subnet_id              = module.vpc.public_subnets[0]
  vpc_security_group_ids = [aws_security_group.tools.id]
  iam_instance_profile   = aws_iam_instance_profile.tools.name
  metadata_options {
    http_tokens                 = "required"
    http_put_response_hop_limit = 2 # lets containers use the role
  }
  root_block_device { volume_size = 40 }
  lifecycle { ignore_changes = [ami] }
  tags = { Name = "release-guard-tools" }
}
resource "aws_eip" "tools" { instance = aws_instance.tools.id }

resource "aws_ecr_repository" "app" {
  name         = "release-guard"
  force_delete = true
}

module "eks" {
  source          = "terraform-aws-modules/eks/aws"
  version         = "~> 20.0"
  cluster_name    = "release-guard"
  cluster_version = var.k8s_version
  vpc_id          = module.vpc.vpc_id
  subnet_ids      = module.vpc.private_subnets

  enable_cluster_creator_admin_permissions = true
  access_entries = {
    tools = {
      principal_arn = aws_iam_role.tools.arn
      policy_associations = {
        admin = {
          policy_arn   = "arn:aws:eks::aws:cluster-access-policy/AmazonEKSClusterAdminPolicy"
          access_scope = { type = "cluster" }
        }
      }
    }
  }
  cluster_security_group_additional_rules = {
    tools = {
      type = "ingress", protocol = "tcp", from_port = 443, to_port = 443
      source_security_group_id = aws_security_group.tools.id
    }
  }
  eks_managed_node_groups = {
    main = { ami_type = "AL2023_x86_64_STANDARD", instance_types = ["t3.large"], min_size = 2, max_size = 2, desired_size = 2 }
  }
}

output "tools_ip" { value = aws_eip.tools.public_ip }
output "ecr_url" { value = aws_ecr_repository.app.repository_url }