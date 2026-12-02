# MonitorAI V3.0 Phase 1 pending items

- Identify the EC2 instance and provide an authorized SSH or SSM connection for preflight. The repository references protected GitHub Actions values for the V2.2 deployment. This workspace has no usable EC2 connection.
- Identify the separate V3 HTTPS hostname and confirm it can route to EC2 independently of V2.2.
- Verify CPU, memory, storage, operating system, Docker, ingress, and security-group readiness on the actual host.
- Run the image build and container smoke tests on a working Docker engine or the V3 CI runner. Configure an approved registry and use the verified image digest for the EC2 release.
- Complete isolated rollout, the administrator bootstrap, and authenticated browser acceptance on EC2. Confirm the V2.2 URL remains available.
- Phase 2 starts after the user reviews and approves the Phase 1 release.
