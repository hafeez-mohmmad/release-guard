# Release Guard: Progress

## Done
- Phase 0: PC setup, Bedrock test, private repo, token, folders, first push
- Phase 1: Terraform infrastructure applied in Tokyo (65 resources)
- Phase 2, Steps 1-5: server checked; Git, Java 21, Jenkins, Docker, Compose, AWS CLI installed
- Phase 2, Step 6: kubectl installed; both nodes Ready for ubuntu and jenkins

## Current step
- Phase 2, Step 7: install Helm and the Argo Rollouts plugin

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