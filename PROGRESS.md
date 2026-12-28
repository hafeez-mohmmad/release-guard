# Release Guard: Progress

## Done
- Phase 0: PC setup, Bedrock test, private repo, token, folders, first push
- Phase 1: Terraform infrastructure applied in Tokyo (65 resources)
- Phase 2: tools server and EKS add-ons complete
- Phase 3: app pushed, 6 tests passed, container ran non-root, /health ok
- Phase 4: agent, dashboard, SonarQube and PostgreSQL running; Bedrock works
- Phase 5: COMPLETE (manifests passed client dry run, collect.py syntax ok, pushed)

## Current step
- Waiting to start Phase 6

## Key values (no secrets)
- Deploy region: ap-northeast-1 (Tokyo)
- State bucket: release-guard-tfstate-357813592528 (ap-south-1)
- Repo URL: https://github.com/hafeez-mohmmad/release-guard.git
- Repo folder on tools server: /home/ubuntu/release-guard
- Terraform folder: CloudShell ~/release-guard/terraform
- EKS cluster: release-guard (Kubernetes 1.37)
- tools_ip: 35.75.139.64
- ecr_url: 357813592528.dkr.ecr.ap-northeast-1.amazonaws.com/release-guard
- Bedrock model ID: openai.gpt-oss-20b-1:0 (ap-northeast-1)
- App: port 8000; APP_ENV, APP_VERSION, FAIL_RATE
- Agent: port 8500 (user admin); SonarQube: port 9000
- Allowed IP: 106.202.111.246
- Placeholders in manifests: __IMAGE__, __VERSION__
- Namespaces: staging, production
- Prometheus: http://mon-kube-prometheus-stack-prometheus.monitoring:9090
- Evidence script: ci/collect.py (needs JUnit, coverage.xml, gate JSON, Trivy JSON, base commit)

## Open problems
- Confirm the agent password change returned 401
- LLM adds points to clean releases (tighten the prompt)
- Check SonarQube's default admin password was changed
- Before the demo: update my_ip again (hotspot IP changes)
- Confirm the GitHub repo is Private