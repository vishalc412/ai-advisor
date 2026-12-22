# Decisions: tls-migration

- **Goal:** Help the team migrate service-to-service calls in Java Spring Boot services from HTTP to HTTPS
- **Building:** agent
- **Status:** UNPROVEN: 5 assumption(s) not tested in real use

## Choices

| # | Topic | Recommended | Chosen | What it leads to |
|---|---|---|---|---|
| D1 | what to build | agent | agent | Recommendation changed from skill because it must run unattended; it cannot ask questions mid-run |
| D2 | cutover | serve HTTP and HTTPS together, move callers, then remove HTTP | serve HTTP and HTTPS together, move callers, then remove HTTP; three runs, no approvals inside a run | Callers and servers must change at the same instant; conflicts with the no-outage requirement |
| D3 | scope of a change | edit code and open pull requests | edit code and open pull requests | Team merge and deploy still apply; the agent never touches the cluster |
| D4 | missing certificate | change nothing and report all missing | change nothing and report all missing | No half-migrated estate; run again after tickets are answered |

## Overrides, and the consequences the user saw

**D2, cutover: first choice was change all services and switch off HTTP in one go, fully automatic, no approvals**

- Gain: One run, no waiting, no long period with two protocols
- Risk (high): During rollout, callers and servers on different versions cannot connect, so calls fail: an outage
- Undoing it later: Roll back every service together; harder if some are already deployed
- Safer way: Agent runs fully automatically: first run adds HTTPS beside HTTP and switches callers; second run removes HTTP after machine checks show no HTTP traffic
- Final answer: "Q1 A, the safer way with three runs."

## Evidence

| # | Type | What | Source | Result |
|---|---|---|---|---|
| E1 | said | Agent should help the team move service-to-service calls in Java Spring Boot services from http to https. Only a vision so far: no project or example; POC later. | - | - |
| E2 | doc | Spring Boot SSL bundles (spring.ssl.bundle, JKS or PEM) configure TLS; a server uses server.ssl.bundle; an SslBundles bean gives code access. Seen as a search summary, page not read in full. Introduced in Boot 3.1. | https://docs.spring.io/spring-boot/reference/features/ssl.html | - |
| E3 | assumption | Client setup differs per HTTP client (RestClient, RestTemplate, WebClient, Feign) so each call site needs checking; TLS may instead be ended by a load balancer or service mesh. | - | untested |
| E4 | repo | The working directory is empty: no code or instruction files for this migration. | working directory listing | - |
| E5 | said | HTTPS ends inside each app; certs come from an internal company CA, requested by the team by ticket; one-way TLS; Spring Boot 2.7 and 3.2, Java 11 and 17; must never happen: an outage. | - | - |
| E6 | said | About 20 separate repositories, deployed on Kubernetes, no service mesh. 'Enough questions, I accept your recommended answers for everything left.' | - | - |
| E7 | doc | HTTP and HTTPS connectors cannot both be set through properties; one is added in code (Tomcat). Seen as search summary; 2.0 docs, not checked on 2.7 or 3.2. | https://docs.spring.io/spring-boot/docs/2.0.3.RELEASE/reference/html/howto-embedded-web-servers.html | - |
| E8 | doc | SSL bundles and RestTemplateBuilder.setSslBundle arrived in Boot 3.1; 2.7 needs an SSLContext and request factory built by hand. Search summary. | https://spring.io/blog/2023/06/07/securing-spring-boot-applications-with-ssl | - |
| E9 | assumption | The company CA will issue certificates for the in-cluster DNS names that callers use, delivered to pods as Kubernetes Secrets. | - | untested |
| E10 | assumption | Adding an HTTP connector in code, with server.port moved to HTTPS, works on the team's Boot 2.7 and 3.2 servlet Tomcat services; WebFlux/Netty services need a different method that is not yet known. | - | untested |
| E11 | assumption | Callers can be found by searching code, configuration and manifests in the listed repositories; some may live elsewhere. | - | untested |
| E12 | assumption | Replacing the default truststore with one holding only the company CA breaks calls to public endpoints, and disabling certificate or hostname checks must never be the fix; probes, scrapers and Services depend on the port and scheme. | - | untested |
