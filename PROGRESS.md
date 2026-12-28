# Release Guard: Progress

## Done
- Phase 0: PC setup, Bedrock test, private repo, token, folders, first push
- Phase 1: Terraform infrastructure applied in Tokyo (65 resources)
- Phase 2: tools server and EKS add-ons complete
- Phase 3: app pushed, 6 tests passed, container ran non-root, /health ok
- Phase 4: COMPLETE (37 tests passed, dashboard opens, Bedrock works from agent container)
- Firewall updated to the new PC IP with Terraform

## Current step
- Change the exposed agent password, then start Phase 5

## Key values (no secrets)
- Deploy region: ap-northeast-1 (Tokyo)
- State bucket: release-guard-tfstate-357813592528 (ap-south-1)
- Repo URL: https://github.com/hafeez-mohmmad/release-guard.git
- Repo folder on tools server: /home/ubuntu/release-guard
- Terraform folder: CloudShell ~/release-guard/terraform
- Terraform init needs: -backend-config bucket and region=ap-south-1
- EKS cluster: release-guard (Kubernetes 1.37)
- tools_ip: 35.75.139.64
- ecr_url: 357813592528.dkr.ecr.ap-northeast-1.amazonaws.com/release-guard
- Bedrock model ID: openai.gpt-oss-20b-1:0 (ap-northeast-1)
- App settings: APP_ENV, APP_VERSION, FAIL_RATE (0 to 1); port 8000
- Allowed IP: 106.202.111.246
- Agent dashboard: http://35.75.139.64:8500 (user admin)
- SonarQube: http://35.75.139.64:9000

## Open problems
- LLM adds points to clean releases (tighten the prompt)
- Check SonarQube's default admin password was changed
- Before the demo: update my_ip again (hotspot IP changes)
- Confirm the GitHub repo is Private