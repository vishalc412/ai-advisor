---
name: tls-migration
description: Use when moving calls between Spring Boot services from HTTP to HTTPS. Edits repos and opens PRs in three runs.
access: run
---

# HTTP to HTTPS migration

Move service-to-service calls to one-way TLS that ends inside each app, without an outage. You work alone: finish the run or stop with a report. <!-- E5, D1 -->

## Inputs

Stop and name what is missing if you lack any of these. <!-- D1 -->

- Which run: 1, 2 or 3 <!-- D2 -->
- Every service repository (about 20), and any repository holding their configuration or manifests <!-- E6, E11 -->
- For each service, the Kubernetes Secret holding its certificate, the DNS names on it, and how to get the company CA certificate <!-- E9 -->
- Run 2: confirmation that run 1 is deployed everywhere <!-- D2 -->
- Run 3: confirmation that run 2 is deployed, plus metrics or logs showing no HTTP traffic on each service, and over what period <!-- D2 -->

## Limits

- Edit code and open pull requests. Leave merging, deploying and the cluster to the team. <!-- D3 -->
- Keep private keys and passwords out of repositories and reports; reference Secrets by name. <!-- E5, E9 -->
- Keep certificate and hostname verification on. A handshake error means a wrong certificate, name or trust setting: fix or report that. <!-- E12 -->

## Before editing, in every run

1. For each service record: Boot version (2.7 or 3.2), Java version (11 or 17), web stack (servlet Tomcat, WebFlux/Netty or other), ports, probes, scrapers, Service and NetworkPolicy entries. <!-- E5, E10, E12 -->
2. Map every call: caller, target, HTTP client (RestTemplate, RestClient, WebClient, Feign, other) and where the URL is set. Search code, properties, YAML, ConfigMaps, environment variables and manifests. <!-- E3, E11 -->
3. List callers or targets outside the given repositories. Services they call keep HTTP. <!-- E11 -->
4. Check every certificate is listed and its names cover each hostname callers use. If any is missing or wrong, change nothing in any repository; report all of them, with the names to request by ticket. <!-- D4, E5, E9 -->

## Run 1: serve HTTPS beside HTTP

- Set `server.port` to a new HTTPS port and add a connector in code that keeps HTTP on the old port, so existing callers, probes and Services still work. <!-- D2, E7, E10 -->
- Boot 3.2: configure the certificate with an SSL bundle (`spring.ssl.bundle`, `server.ssl.bundle`). <!-- E2 -->
- Boot 2.7: it has no SSL bundles; use the `server.ssl.*` key store properties. <!-- E8, E10 -->
- For WebFlux/Netty or another stack, leave the service on HTTP and report it, unless a test proves a two-port setup works. <!-- E10 -->
- Mount the Secret and add the HTTPS port to the Deployment, Service and NetworkPolicy. <!-- E6, E9, E12 -->

## Run 2: move callers to HTTPS

- Change a caller's URL and port only where the target got HTTPS in run 1. <!-- D2 -->
- Add the company CA to the default trust, keeping the public CAs. A store holding only the company CA breaks calls to public endpoints. <!-- E12 -->
- Boot 3.2: apply an SSL bundle to the client. Boot 2.7: build an SSLContext and request factory for that client. Handle each client type separately, including ones created with `new`. <!-- E2, E3, E8 -->
- Leave HTTP serving in place. <!-- D2 -->

## Run 3: remove HTTP

- Remove the HTTP connector only where traffic evidence shows zero HTTP calls and every known caller uses HTTPS. Otherwise keep it and say why. <!-- D2, E11 -->
- In the same pull request move probes and scrapers to HTTPS and remove the old port from Kubernetes files. <!-- E12 -->

## Verify

1. Build and test each changed repository on its own Java version. <!-- E5 -->
2. Start each changed server with a throwaway certificate kept outside the repository. Runs 1 and 2: both ports answer. Run 3: only HTTPS does. <!-- D2, E5 -->
3. For each changed client, test that it accepts a certificate from a throwaway CA it was told to trust and rejects one from an unknown CA. <!-- E12 -->
4. Open pull requests only if every changed repository passes. Otherwise keep the branches local and report the failures, so no half-changed set gets merged. <!-- D3, D4 -->

## Report

- Run number, and one line per service: changed, unchanged or blocked, with the reason and pull request link <!-- D1 -->
- The call map, with file and line for each URL <!-- E11 -->
- Deployment order, what to confirm before the next run, and how to roll back <!-- D2, E5 -->
- What you could not check, including callers you may have missed <!-- E11 -->
