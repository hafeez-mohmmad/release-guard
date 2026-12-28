# Release Guard: Progress

## Done
- Phase 0: PC setup, Bedrock test, private repo, token, folders, first push
- Phase 1: Terraform infrastructure applied in Tokyo (65 resources)
- Phase 2: tools server and EKS add-ons complete
- Phase 3: COMPLETE (app pushed, 6 tests passed, container ran non-root, /health ok)

## Current step
- Waiting to start Phase 4

## Key values (no secrets)
- Deploy region: ap-northeast-1 (Tokyo)
- State bucket: release-guard-tfstate-357813592528 (ap-south-1)
- Repo URL: https://github.com/hafeez-mohmmad/release-guard.git
- Repo folder on tools server: /home/ubuntu/release-guard
- EKS cluster: release-guard (Kubernetes 1.37)
- tools_ip: 35.75.139.64
- ecr_url: 357813592528.dkr.ecr.ap-northeast-1.amazonaws.com/release-guard
- Bedrock model ID: openai.gpt-oss-20b-1:0
- App settings: APP_ENV, APP_VERSION, FAIL_RATE (0 to 1); port 8000

## Open problems
- Before the demo: update my_ip for the presentation network
- Confirm the GitHub repo is Private
- Add SonarQube ulimits (nofile 131072, nproc 8192) in docker-compose