// Release Guard: test -> quality gate -> scan -> push -> risk -> staging -> approval -> canary
// Any failed command stops the pipeline, so a missing report or agent never leads to a deploy.

// Send a JSON file to the risk agent and return its reply
def agentPost(String path, String bodyFile) {
    def reply
    withCredentials([usernamePassword(credentialsId: 'agent-token',
                     usernameVariable: 'AUTH_USER', passwordVariable: 'AUTH_PASS')]) {
        withEnv(["API=http://localhost:8500${path}", "BODY=${bodyFile}"]) {
            reply = sh(returnStdout: true, script: '''
                curl -fsS --max-time 120 -u "$AUTH_USER:$AUTH_PASS" \
                  -H "Content-Type: application/json" -d "@$BODY" "$API"
            ''').trim()
        }
    }
    return reply
}

// Read from the risk agent
def agentGet(String path) {
    def reply
    withCredentials([usernamePassword(credentialsId: 'agent-token',
                     usernameVariable: 'AUTH_USER', passwordVariable: 'AUTH_PASS')]) {
        withEnv(["API=http://localhost:8500${path}"]) {
            reply = sh(returnStdout: true, script: '''
                curl -fsS --max-time 30 -u "$AUTH_USER:$AUTH_PASS" "$API"
            ''').trim()
        }
    }
    return reply
}

// Tell the agent how an approved release ended, and why if it failed
def reportOutcome(String result) {
    if (env.REPORT_OUTCOME == 'true') {
        sh "python3 ci/explain.py ${result}"
        agentPost("/releases/${env.RELEASE_ID}/outcome", 'reports/outcome.json')
    }
}

pipeline {
    agent any
    triggers { pollSCM('H/2 * * * *') }        // check GitHub about every 2 minutes
    options { disableConcurrentBuilds() }      // one release at a time

    environment {
        REGION   = 'ap-northeast-1'
        REGISTRY = '357813592528.dkr.ecr.ap-northeast-1.amazonaws.com'
    }

    stages {
        stage('Test') {
            steps {
                script {
                    env.VERSION = "${env.BUILD_NUMBER}-${env.GIT_COMMIT.take(7)}"
                    env.IMAGE = "${env.REGISTRY}/release-guard:${env.VERSION}"
                }
                // Remove old reports so they can never be reused
                sh 'rm -rf reports .scannerwork && mkdir -p reports .scannerwork'
                sh '''
                    docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp \
                      -v "$WORKSPACE:/usr/src" -w /usr/src/app python:3.13-slim sh -c '
                      python -m venv /tmp/venv &&
                      /tmp/venv/bin/pip install -q -r requirements-dev.txt &&
                      /tmp/venv/bin/pytest --junitxml=../reports/junit.xml \
                        --cov --cov-config=.coveragerc --cov-report=xml:../reports/coverage.xml'
                '''
            }
        }

        stage('Quality gate') {
            steps {
                withCredentials([string(credentialsId: 'sonar-token', variable: 'SONAR_TOKEN')]) {
                    sh '''
                        docker run --rm --network host -u "$(id -u):$(id -g)" \
                          -e SONAR_HOST_URL=http://localhost:9000 -e SONAR_TOKEN \
                          -e SONAR_USER_HOME=/tmp/.sonar \
                          -v "$WORKSPACE:/usr/src" sonarsource/sonar-scanner-cli \
                          -Dsonar.projectKey=release-guard \
                          -Dsonar.sources=app -Dsonar.tests=app \
                          -Dsonar.test.inclusions=app/test_*.py \
                          -Dsonar.exclusions=app/test_*.py \
                          -Dsonar.python.version=3.13 \
                          -Dsonar.python.coverage.reportPaths=reports/coverage.xml \
                          -Dsonar.working.directory=/usr/src/.scannerwork
                    '''
                    script {
                        // Wait for SonarQube to finish, then save the gate result
                        def task = readProperties file: '.scannerwork/report-task.txt'
                        def analysisId
                        timeout(time: 5, unit: 'MINUTES') {
                            waitUntil {
                                def reply = readJSON text: sh(returnStdout: true, script:
                                    "curl -fsS -u \"\$SONAR_TOKEN:\" 'http://localhost:9000/api/ce/task?id=${task.ceTaskId}'")
                                if (reply.task.status in ['FAILED', 'CANCELED']) {
                                    error 'SonarQube analysis failed'
                                }
                                analysisId = reply.task.analysisId
                                return reply.task.status == 'SUCCESS'
                            }
                        }
                        sh "curl -fsS -u \"\$SONAR_TOKEN:\" -o reports/gate.json 'http://localhost:9000/api/qualitygates/project_status?analysisId=${analysisId}'"
                    }
                }
            }
        }

        stage('Build and scan') {
            steps {
                sh '''
                    docker build --pull -t "$IMAGE" app
                    # Image: known vulnerabilities that have a fix, and secrets
                    trivy image --scanners vuln,secret --ignore-unfixed \
                      --format json -o reports/trivy-image.json "$IMAGE"
                    # App source and Kubernetes files
                    trivy fs --scanners vuln,secret,misconfig \
                      --format json -o reports/trivy-app.json app
                    trivy config --format json -o reports/trivy-k8s.json k8s
                '''
            }
        }

        stage('Push to ECR') {
            steps {
                sh '''
                    aws ecr get-login-password --region "$REGION" |
                      docker login --username AWS --password-stdin "$REGISTRY"
                    docker push "$IMAGE"
                '''
            }
        }

        stage('Risk assessment') {
            steps {
                script {
                    // Compare with the last successful build, or the previous commit
                    env.BASE = env.GIT_PREVIOUS_SUCCESSFUL_COMMIT ?: 'HEAD~1'
                }
                sh '''
                    python3 ci/collect.py --version "$VERSION" --base "$BASE" \
                      --junit reports/junit.xml --coverage reports/coverage.xml \
                      --gate reports/gate.json \
                      --trivy reports/trivy-image.json reports/trivy-app.json reports/trivy-k8s.json \
                      --out reports/evidence.json
                '''
                script {
                    def risk = readJSON text: agentPost('/assess', 'reports/evidence.json')
                    if (!risk.id || !(risk.decision in ['deploy', 'approval', 'block'])) {
                        error 'The agent gave no usable decision'
                    }
                    env.RELEASE_ID = "${risk.id}"
                    env.DECISION = risk.decision
                    env.SCORE = "${risk.score}"
                    echo "Risk score ${env.SCORE}: ${env.DECISION}"
                    if (env.DECISION == 'block') {
                        error 'Release blocked by the risk agent'
                    }
                    // 'deploy' is already approved, so its outcome must be reported
                    env.REPORT_OUTCOME = "${env.DECISION == 'deploy'}"
                }
            }
        }

        stage('Staging and smoke test') {
            steps {
                script { env.CURRENT_STAGE = 'staging' }
                sh '''
                    sed "s|__IMAGE__|$IMAGE|g; s|__VERSION__|$VERSION|g" k8s/staging.yaml > reports/staging.yaml
                    kubectl apply -f reports/staging.yaml
                    kubectl -n staging rollout status deployment/release-guard --timeout=180s
                    # Call the app through its Service and check the version
                    kubectl -n staging exec deploy/release-guard -- python -c "
import json, urllib.request
get = lambda p: json.load(urllib.request.urlopen('http://release-guard' + p, timeout=10))
assert get('/health') == {'status': 'ok'}
assert get('/version')['version'] == '$VERSION'
print('Smoke test passed')
"
                '''
            }
        }

        stage('Approval') {
            when { environment name: 'DECISION', value: 'approval' }
            steps {
                script {
                    def status = 'pending'
                    echo "Risk score ${env.SCORE}. Approve or reject release ${env.RELEASE_ID} on the dashboard."
                    try {
                        timeout(time: 30, unit: 'MINUTES') {
                            waitUntil(initialRecurrencePeriod: 5000) {
                                status = readJSON(text: agentGet("/releases/${env.RELEASE_ID}")).status.toString()
                                return status != 'pending'
                            }
                        }
                    } catch (err) {
                        // Abort, timeout or an unreachable agent counts as a rejection
                        writeJSON file: 'reports/approval.json', json: [approved: false, approver: 'rejected or timed out']
                        agentPost("/releases/${env.RELEASE_ID}/approval", 'reports/approval.json')
                        throw err
                    }
                    if (status != 'approved') {
                        error 'Release rejected on the dashboard'
                    }
                    env.REPORT_OUTCOME = 'true'
                }
            }
        }

        stage('Production canary') {
            steps {
                script {
                    env.CURRENT_STAGE = 'production canary'
                    env.CANARY_START = sh(returnStdout: true, script: 'date -u +%Y-%m-%dT%H:%M:%SZ').trim()
                }
                sh '''
                    sed "s|__IMAGE__|$IMAGE|g; s|__VERSION__|$VERSION|g" k8s/production.yaml > reports/production.yaml
                    kubectl apply -f reports/production.yaml
                    kubectl apply -f k8s/traffic.yaml
                    # Fails if the canary is rolled back or takes too long
                    kubectl argo rollouts status release-guard -n production --timeout 15m
                    kubectl -n production get pods -l app=release-guard
                '''
            }
        }
    }

    post {
        success      { script { reportOutcome('success') } }
        unsuccessful { script { reportOutcome('failed') } }
        always       { archiveArtifacts artifacts: 'reports/*', allowEmptyArchive: true }
    }
}
