{{/*
Resolved primary workload kind (Deployment | Rollout | StatefulSet | DaemonSet | Job | CronJob).
*/}}
{{- define "app.workloadKind" -}}
{{- default "Deployment" .Values.workload.kind -}}
{{- end -}}

{{/*
Whether the primary workload is a batch workload (Job or CronJob).
*/}}
{{- define "app.isJobWorkload" -}}
{{- $kind := include "app.workloadKind" . -}}
{{- if or (eq $kind "Job") (eq $kind "CronJob") -}}true{{- end -}}
{{- end -}}

{{/*
Whether a Kubernetes Service should be rendered.
Auto-enabled for Deployment/Rollout/StatefulSet/DaemonSet, auto-disabled for Job/CronJob unless explicitly enabled.
*/}}
{{- define "app.serviceEnabled" -}}
{{- if kindIs "bool" .Values.service.enabled -}}
  {{- if .Values.service.enabled -}}true{{- end -}}
{{- else if and (not (include "app.isJobWorkload" .)) (include "app.hasAnyPort" .) -}}
true
{{- end -}}
{{- end -}}

{{/*
Workload-level metadata annotations (reloader + commonAnnotations).
*/}}
{{- define "app.workloadAnnotations" -}}
{{- $isJob := include "app.isJobWorkload" . -}}
{{- if or (and .Values.reloader.enabled (not $isJob)) .Values.commonAnnotations -}}
annotations:
  {{- if and .Values.reloader.enabled (not $isJob) }}
  reloader.stakater.com/auto: "true"
  {{- end }}
  {{- with .Values.commonAnnotations }}
  {{- toYaml . | nindent 2 }}
  {{- end }}
{{- end -}}
{{- end -}}

{{/*
Reusable primary container specification.
Accepts a dict:
  root:          $ (required)
  name:          container name (default "app")
  command:       optional command list override
  args:          optional args list override
  includePorts:  bool (default true)
  includeProbes: bool (default true)
  resources:     optional resources map override
*/}}
{{- define "app.containerSpec" -}}
{{- $root := .root -}}
{{- $name := default "app" .name -}}
{{- $command := $root.Values.command -}}
{{- if hasKey . "command" }}{{- $command = .command -}}{{- end -}}
{{- $args := list -}}
{{- if hasKey . "args" -}}
  {{- $args = .args -}}
{{- else if kindIs "slice" $root.Values.args -}}
  {{- $args = $root.Values.args -}}
{{- else if $root.Values.appkitDefaults -}}
  {{- $args = list "serve" -}}
{{- end -}}
{{- $includePorts := true -}}
{{- if hasKey . "includePorts" }}{{- $includePorts = .includePorts -}}{{- end -}}
{{- $includeProbes := true -}}
{{- if hasKey . "includeProbes" }}{{- $includeProbes = .includeProbes -}}{{- end -}}
{{- $resources := $root.Values.resources -}}
{{- if and (hasKey . "resources") .resources }}{{- $resources = .resources -}}{{- end -}}
name: {{ $name }}
image: {{ include "app.image" $root | quote }}
imagePullPolicy: {{ $root.Values.image.pullPolicy }}
{{- with $command }}
command:
  {{- toYaml . | nindent 2 }}
{{- end }}
{{- with $args }}
args:
  {{- toYaml . | nindent 2 }}
{{- end }}
{{- with $root.Values.securityContext }}
securityContext:
  {{- toYaml . | nindent 2 }}
{{- end }}
{{- if and $includePorts (include "app.hasAnyPort" $root) }}
ports:
  {{- if include "app.portEnabled" (dict "root" $root "name" "http") }}
  - name: http
    containerPort: {{ $root.Values.ports.http.port }}
    protocol: TCP
  {{- end }}
  {{- if include "app.portEnabled" (dict "root" $root "name" "grpc") }}
  - name: grpc
    containerPort: {{ $root.Values.ports.grpc.port }}
    protocol: TCP
  {{- end }}
  {{- if include "app.portEnabled" (dict "root" $root "name" "httpInternal") }}
  - name: http-internal
    containerPort: {{ $root.Values.ports.httpInternal.port }}
    protocol: TCP
  {{- end }}
  {{- if include "app.portEnabled" (dict "root" $root "name" "mcp") }}
  - name: mcp
    containerPort: {{ $root.Values.ports.mcp.port }}
    protocol: TCP
  {{- end }}
  {{- if include "app.portEnabled" (dict "root" $root "name" "admin") }}
  - name: admin
    containerPort: {{ $root.Values.ports.admin.port }}
    protocol: TCP
  {{- end }}
  {{- range $root.Values.ports.extra }}
  - name: {{ .name }}
    containerPort: {{ .port }}
    protocol: {{ default "TCP" .protocol }}
  {{- end }}
{{- end }}
{{- $secretFiles := $root.Values.secretFiles -}}
{{- if and (hasKey . "secretFiles") (gt (len .secretFiles) 0) }}{{- $secretFiles = .secretFiles -}}{{- end -}}
{{- $env := include "app.containerEnv" (dict "root" $root "secretFiles" $secretFiles) | trim }}
{{- if $env }}
env:
  {{- $env | nindent 2 }}
{{- end }}
{{- $envFrom := include "app.containerEnvFrom" $root | trim }}
{{- if $envFrom }}
envFrom:
  {{- $envFrom | nindent 2 }}
{{- end }}
{{- if $includeProbes }}
{{- if include "app.probeEnabled" (dict "root" $root "name" "liveness") }}
livenessProbe:
  httpGet:
    path: {{ $root.Values.probes.liveness.path }}
    port: {{ $root.Values.probes.liveness.port }}
  initialDelaySeconds: {{ $root.Values.probes.liveness.initialDelaySeconds }}
  periodSeconds: {{ $root.Values.probes.liveness.periodSeconds }}
  timeoutSeconds: {{ $root.Values.probes.liveness.timeoutSeconds }}
  failureThreshold: {{ $root.Values.probes.liveness.failureThreshold }}
{{- end }}
{{- if include "app.probeEnabled" (dict "root" $root "name" "readiness") }}
readinessProbe:
  httpGet:
    path: {{ $root.Values.probes.readiness.path }}
    port: {{ $root.Values.probes.readiness.port }}
  initialDelaySeconds: {{ $root.Values.probes.readiness.initialDelaySeconds }}
  periodSeconds: {{ $root.Values.probes.readiness.periodSeconds }}
  timeoutSeconds: {{ $root.Values.probes.readiness.timeoutSeconds }}
  failureThreshold: {{ $root.Values.probes.readiness.failureThreshold }}
{{- end }}
{{- if include "app.probeEnabled" (dict "root" $root "name" "startup") }}
startupProbe:
  httpGet:
    path: {{ $root.Values.probes.startup.path }}
    port: {{ $root.Values.probes.startup.port }}
  initialDelaySeconds: {{ $root.Values.probes.startup.initialDelaySeconds }}
  periodSeconds: {{ $root.Values.probes.startup.periodSeconds }}
  timeoutSeconds: {{ $root.Values.probes.startup.timeoutSeconds }}
  failureThreshold: {{ $root.Values.probes.startup.failureThreshold }}
{{- end }}
{{- end }}
{{- with $resources }}
resources:
  {{- toYaml . | nindent 2 }}
{{- end }}
{{- $mounts := include "app.volumeMounts" (dict "root" $root "secretFiles" $secretFiles) | trim }}
{{- if $mounts }}
volumeMounts:
  {{- $mounts | nindent 2 }}
{{- end }}
{{- end -}}

{{/*
Reusable PodSpec helper shared across Deployment, Rollout, StatefulSet, DaemonSet, Job, CronJob,
PreSync Migration Job, and custom extraDeploy templates.
Accepts a dict:
  root:            $ (required)
  isJob:           bool (default false)
  isDaemonSet:     bool (default false)
  restartPolicy:   string (default "Never" when isJob=true; omitted otherwise)
  containerName:   string (default "app")
  command:         optional command override
  args:            optional args override
  includePorts:    bool (default not isJob)
  includeProbes:   bool (default not isJob)
  includeSidecars: bool (default not isJob)
  resources:       optional resources override
*/}}
{{- define "app.podSpec" -}}
{{- $root := .root -}}
{{- $isJob := default false .isJob -}}
{{- $isDaemonSet := default false .isDaemonSet -}}
{{- $includePorts := not $isJob -}}
{{- if hasKey . "includePorts" }}{{- $includePorts = .includePorts -}}{{- end -}}
{{- $includeProbes := not $isJob -}}
{{- if hasKey . "includeProbes" }}{{- $includeProbes = .includeProbes -}}{{- end -}}
{{- $includeSidecars := not $isJob -}}
{{- if hasKey . "includeSidecars" }}{{- $includeSidecars = .includeSidecars -}}{{- end -}}
{{- $containerArgs := dict
  "root" $root
  "name" (default "app" .containerName)
  "includePorts" $includePorts
  "includeProbes" $includeProbes
-}}
{{- if hasKey . "command" }}{{- $_ := set $containerArgs "command" .command -}}{{- end -}}
{{- if hasKey . "args" }}{{- $_ := set $containerArgs "args" .args -}}{{- end -}}
{{- if hasKey . "resources" }}{{- $_ := set $containerArgs "resources" .resources -}}{{- end -}}
{{- $secretFiles := $root.Values.secretFiles -}}
{{- if and (hasKey . "secretFiles") (gt (len .secretFiles) 0) -}}
  {{- $secretFiles = .secretFiles -}}
  {{- $_ := set $containerArgs "secretFiles" $secretFiles -}}
{{- end -}}
{{- $saName := include "app.serviceAccountName" $root -}}
{{- if and (hasKey . "serviceAccountName") .serviceAccountName }}{{- $saName = .serviceAccountName -}}{{- end -}}
serviceAccountName: {{ $saName }}
automountServiceAccountToken: {{ $root.Values.serviceAccount.automount }}
{{- if $isJob }}
restartPolicy: {{ default "Never" .restartPolicy }}
{{- else }}
terminationGracePeriodSeconds: {{ $root.Values.lifecycle.terminationGracePeriodSeconds }}
{{- end }}
{{- with $root.Values.imagePullSecrets }}
imagePullSecrets:
  {{- toYaml . | nindent 2 }}
{{- end }}
{{- with $root.Values.podSecurityContext }}
securityContext:
  {{- toYaml . | nindent 2 }}
{{- end }}
{{- if and (not $isJob) $root.Values.initContainers }}
initContainers:
  {{- toYaml $root.Values.initContainers | nindent 2 }}
{{- end }}
containers:
  - {{ include "app.containerSpec" $containerArgs | indent 4 | trim }}
  {{- if and $includeSidecars $root.Values.sidecars }}
  {{- toYaml $root.Values.sidecars | nindent 2 }}
  {{- end }}
{{- $vols := include "app.volumes" (dict "root" $root "secretFiles" $secretFiles) | trim }}
{{- if $vols }}
volumes:
  {{- $vols | nindent 2 }}
{{- end }}
{{- with $root.Values.nodeSelector }}
nodeSelector:
  {{- toYaml . | nindent 2 }}
{{- end }}
{{- with $root.Values.tolerations }}
tolerations:
  {{- toYaml . | nindent 2 }}
{{- end }}
{{- with $root.Values.affinity }}
affinity:
  {{- toYaml . | nindent 2 }}
{{- end }}
{{- if and (not $isJob) (not $isDaemonSet) }}
{{- if $root.Values.topologySpreadConstraints }}
topologySpreadConstraints:
  {{- toYaml $root.Values.topologySpreadConstraints | nindent 2 }}
{{- else }}
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        {{- include "app.selectorLabels" $root | nindent 8 }}
{{- end }}
{{- end }}
{{- end -}}

{{/*
Reusable PodTemplateSpec (metadata + spec).
Accepts the same dict as app.podSpec plus optional extraLabels and extraAnnotations maps.
*/}}
{{- define "app.podTemplate" -}}
{{- $root := .root -}}
metadata:
  labels:
    {{- include "app.labels" $root | nindent 4 }}
    {{- with $root.Values.podLabels }}
    {{- toYaml . | nindent 4 }}
    {{- end }}
    {{- with .extraLabels }}
    {{- toYaml . | nindent 4 }}
    {{- end }}
  {{- if or $root.Values.podAnnotations .extraAnnotations }}
  annotations:
    {{- with $root.Values.podAnnotations }}
    {{- toYaml . | nindent 4 }}
    {{- end }}
    {{- with .extraAnnotations }}
    {{- toYaml . | nindent 4 }}
    {{- end }}
  {{- end }}
spec:
  {{- include "app.podSpec" . | nindent 2 }}
{{- end -}}
