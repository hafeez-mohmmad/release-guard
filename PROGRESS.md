# Release Guard: Progress

## Done
- Phase 0: PC setup, Bedrock test, private repo, token, folders, first push
- Phase 1: Terraform infrastructure applied in Tokyo (65 resources)
- Phase 2: COMPLETE
  - Git, Java 21, Jenkins, Docker, Compose, AWS CLI, kubectl installed
  - Helm v4.3.3 and Argo Rollouts plugin v1.11.0 installed
  - SonarQube kernel settings set; ubuntu and jenkins in docker group
  - Argo Rollouts v1.11.0 on EKS (server-side apply)
  - kube-prometheus-stack on EKS (release mon, namespace monitoring)
  - Final check passed

## Current step
- Waiting to start Phase 3

## Key values (no secrets)
- Deploy region: ap-northeast-1 (Tokyo)
- State bucket: release-guard-tfstate-357813592528 (ap-south-1)
- Repo URL: https://github.com/hafeez-mohmmad/release-guard.git
- EKS cluster: release-guard (Kubernetes 1.37)
- tools_ip: 35.75.139.64
- ecr_url: 357813592528.dkr.ecr.ap-northeast-1.amazonaws.com/release-guard
- Bedrock model ID: openai.gpt-oss-20b-1:0

## Open problems
- Before the demo: update my_ip for the presentation network
- Confirm the GitHub repo is Private
- Add SonarQube ulimits (nofile 131072, nproc 8192) in docker-compose