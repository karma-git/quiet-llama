# 06. Resiliency and Fault Injection

## Chapter overview
This chapter covers Istio's resilience features and how to test service behavior with fault injection.

The main goals are to

- set request timeouts and retries
- implement circuit breaking and outlier detection
- test failure handling with aborts and delays.

## Strategies and Goals for Resiliency

**Resilience** is the ability to recover from failures and keep serving requests. The goal is to restore normal operation after a disruption.

Monitoring and testing help teams recognize failures and check recovery. In an isolated environment, Istio can introduce errors or latency into service calls to test the response.

**Load balancing** is one resilience strategy. It distributes requests among multiple hosts.

## Request Timeouts and Retries

### Request Timeouts
A timeout limits how long Envoy waits for an upstream response. In the configuration covered here, route timeouts are disabled by default. Set the `timeout` field in a VirtualService.
```yaml
apiVersion: networking.istio.io/v1alpha3
kind: VirtualService
metadata:
  name: backend
spec:
  hosts:
    - backend.default.svc.cluster.local
  http:
    - route:
        - destination:
            host: backend.default.svc.cluster.local
      timeout: 2s
```
Exceeding the timeout can produce HTTP 504 Gateway Timeout. The `x-envoy-upstream-rq-timeout-ms` header can override the timeout for a particular request where supported.

### Retries
The default retry policy discussed in the course allows **two retries** for eligible failures such as HTTP 503 with backoff starting around 25 ms. If retries fail, the caller receives an error.

```yaml
http:
  - route:
      - destination:
          host: backend.default.svc.cluster.local
    retries:
      attempts: 5
      perTryTimeout: 1s
```

### Retry Configurations with Conditions
Use `retryOn` to specify retry conditions. Separate multiple values with commas.
```yaml
retries:
  attempts: 5
  perTryTimeout: 1s
  retryOn: "409"
  # or "409, 503, 500"
```
> The Gateway API also exposes timeout and retry settings through HTTPRoute. As of the August 2025 course notes, timeouts were in the standard channel and retries were experimental.

## Circuit Breaker and Outlier Detection

A **DestinationRule** sets policies for the destination host. The `connectionPool` field limits connections and requests. The `outlierDetection` field temporarily removes unhealthy hosts from load balancing.

### Circuit Breakers (`connectionPool`)
Envoy uses connection pool limits for circuit breaking. Once a limit is reached, failing fast helps protect an overloaded upstream.

TCP settings also apply to HTTP connections. HTTP settings add request-level limits. An overflow can result in **HTTP 503**.

```yaml
apiVersion: networking.istio.io/v1alpha3
kind: DestinationRule
metadata:
  name: backend
spec:
  host: backend.default.svc.cluster.local
  trafficPolicy:
    connectionPool:
      tcp:
        maxConnections: 5
        connectTimeout: 5s
        maxConnectionDuration: 15s
      http:
        http1MaxPendingRequests: 10
        http2MaxRequests: 5
        maxRequestsPerConnection: 2
```
`tcp.*` controls maximum connections, connection timeout and maximum connection duration. The fields have defaults.
`http.*` controls active and queued requests, requests per connection and related options for HTTP/1.1, HTTP/2 and gRPC.

**A host remains in the pool after circuit breaking.** Outlier detection controls whether it gets removed.

### Outlier Detection
Outlier detection identifies failing hosts and temporarily ejects them from the pool. Two groups of settings govern it.

1. The number of consecutive errors that triggers ejection.
2. How long ejection lasts and how much of the pool can be unavailable at once.

```yaml
    outlierDetection:
      consecutive5xxErrors: 10
      interval: 5s
      baseEjectionTime: 10s
      maxEjectionPercent: 20
```

- `consecutive5xxErrors: 10` sets the threshold to ten consecutive 5xx responses.
- `baseEjectionTime: 10s` sets the base duration of ejection.
- `interval: 5s` sets the analysis interval.
- `maxEjectionPercent: 20` limits simultaneous ejections to 20% of the pool. For example, up to 20 hosts in a pool of 100 may be ejected.

## Fault Injection

In a test deployment the `fault` field on a **VirtualService** HTTP route can simulate two kinds of failure.

- **Aborts** return errors to simulate upstream failures.
- **Delays** simulate network latency or overloaded services.

### delay
```yaml
http:
  - fault:
      delay:
        percentage:
          value: 50
        fixedDelay: 8s
    route:
      - destination:
          host: backend.default.svc.cluster.local
```
This adds an eight-second delay to half of the requests to the backend.

### abort (httpStatus)
```yaml
http:
  - fault:
      abort:
        percentage:
          value: 10
        httpStatus: 404
    route:
      - destination:
          host: backend.default.svc.cluster.local
```
Ten percent of requests receive HTTP 404.

### abort (grpcStatus)
```yaml
http:
  - fault:
      abort:
        percentage:
          value: 1
        grpcStatus: "PERMISSION_DENIED"
    route:
      - destination:
          host: backend.default.svc.cluster.local
```
One percent of requests receive gRPC status `PERMISSION_DENIED`. The `httpStatus` field takes an integer and `grpcStatus` takes a string.

## Lab Exercise
**Lab 6. Configuring a Circuit Breaker** is available as a PDF on the course portal.

## Chapter Summary
You should now be able to

- configure request timeouts and retries
- combine circuit breakers with outlier detection
- use aborts and delays to test resilience.

## Knowledge Check
Complete the optional knowledge check independently on the course portal.
