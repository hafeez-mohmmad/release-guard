# Release Guard: Progress

## Done
- Phase 0: PC setup, Bedrock test, private repo, token, folders, first push
- Phase 1: Terraform infrastructure applied in Tokyo
- Phase 2: tools server and EKS add-ons complete
- Phase 3: app pushed, 6 tests passed, container ran non-root, /health ok
- Phase 4: agent, dashboard, SonarQube and PostgreSQL running; Bedrock works
- Phase 5: manifests and evidence script complete
- Phase 6: pipeline complete; release 7-d929472 (score 29) healthy in production, 4/4 pods

## Current step
- Waiting to start Phase 7

## Key values (no secrets)
- Deploy region: ap-northeast-1 (Tokyo)
- State bucket: release-guard-tfstate-357813592528 (ap-south-1)
- Terraform: Mumbai CloudShell, ~/release-guard/terraform
- Repo URL: https://github.com/hafeez-mohmmad/release-guard.git (branch main)
- Repo folder on tools server: /home/ubuntu/release-guard
- EKS cluster: release-guard (Kubernetes 1.37)
- tools_ip: 35.75.139.64
- ecr_url: 357813592528.dkr.ecr.ap-northeast-1.amazonaws.com/release-guard
- Bedrock model ID: openai.gpt-oss-20b-1:0 (ap-northeast-1)
- Jenkins: port 8080; agent: port 8500; SonarQube: port 9000
- Jenkins credential IDs: agent-token, sonar-token, github
- Allowed IP: 106.202.99.247

## Open problems
- staging.yaml uses ":latest" (Medium)
- LLM adds points to clean releases (tighten the prompt)
- Confirm the agent and SonarQube default passwords were changed
- Before the demo: update my_ip for the presentation network
- Confirm the GitHub repo is Private