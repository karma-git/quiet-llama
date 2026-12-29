{{/*
Expand the name of the chart.
*/}}
{{- define "app.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{/*
Create a default fully qualified app name.
If fullnameOverride is empty, uses Release.Name (cleanest for universal app chart releases like `helm install orders oci://.../app`).
*/}}
{{- define "app.fullname" -}}
{{- if .Values.fullnameOverride -}}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" -}}
{{- else if .Values.nameOverride -}}
{{- printf "%s-%s" .Release.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}

{{/*
Common chart label.
*/}}
{{- define "app.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{/*
Selector labels.
*/}}
{{- define "app.selectorLabels" -}}
app.kubernetes.io/name: {{ include "app.fullname" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{/*
Common labels (including optional Backstage kubernetes-id).
*/}}
{{- define "app.labels" -}}
helm.sh/chart: {{ include "app.chart" . }}
{{ include "app.selectorLabels" . }}
{{- if .Values.image.tag }}
app.kubernetes.io/version: {{ .Values.image.tag | quote }}
{{- else if .Values.image.digest }}
app.kubernetes.io/version: {{ .Values.image.digest | trimPrefix "sha256:" | trunc 12 | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- if .Values.backstage.system }}
app.kubernetes.io/part-of: {{ .Values.backstage.system | quote }}
{{- end }}
{{- if .Values.backstage.kubernetesId }}
backstage.io/kubernetes-id: {{ .Values.backstage.kubernetesId | quote }}
{{- end }}
{{- with .Values.commonLabels }}
{{ toYaml . }}
{{- end }}
{{- end -}}

{{/*
ServiceAccount name.
*/}}
{{- define "app.serviceAccountName" -}}
{{- if .Values.serviceAccount.create -}}
{{- default (include "app.fullname" .) .Values.serviceAccount.name -}}
{{- else -}}
{{- default "default" .Values.serviceAccount.name -}}
{{- end -}}
{{- end -}}

{{/*
Full container image reference.
*/}}
{{- define "app.image" -}}
{{- $repo := required "image.repository is required" .Values.image.repository -}}
{{- if .Values.image.digest -}}
{{- printf "%s@%s" $repo .Values.image.digest -}}
{{- else if .Values.image.tag -}}
{{- printf "%s:%s" $repo .Values.image.tag -}}
{{- else -}}
{{- fail "at least one of image.tag or image.digest is required" -}}
{{- end -}}
{{- end -}}

{{/*
Resolve whether a named standard port (http, grpc, httpInternal, mcp, admin) is enabled.
Accepts a dict with {root, name}.
*/}}
{{- define "app.portEnabled" -}}
{{- $spec := index .root.Values.ports .name -}}
{{- if kindIs "bool" $spec.enabled -}}
  {{- if $spec.enabled -}}true{{- end -}}
{{- else if and .root.Values.appkitDefaults (ne .name "mcp") -}}
  true
{{- end -}}
{{- end -}}

{{/*
Whether at least one container/service port is enabled (standard or extra).
*/}}
{{- define "app.hasAnyPort" -}}
{{- if or (include "app.portEnabled" (dict "root" . "name" "http")) (include "app.portEnabled" (dict "root" . "name" "grpc")) (include "app.portEnabled" (dict "root" . "name" "httpInternal")) (include "app.portEnabled" (dict "root" . "name" "mcp")) (include "app.portEnabled" (dict "root" . "name" "admin")) (gt (len .Values.ports.extra) 0) -}}
true
{{- end -}}
{{- end -}}

{{/*
Resolve whether a named probe (liveness, readiness, startup) is enabled.
Accepts a dict with {root, name}.
*/}}
{{- define "app.probeEnabled" -}}
{{- $spec := index .root.Values.probes .name -}}
{{- if kindIs "bool" $spec.enabled -}}
  {{- if $spec.enabled -}}true{{- end -}}
{{- else if .root.Values.appkitDefaults -}}
  true
{{- end -}}
{{- end -}}

{{/*
Bitnami-style tplvalues render helper supporting both template strings and YAML maps/objects.
Usage: {{ include "app.tplvalues.render" (dict "value" . "context" $) }}
*/}}
{{- define "app.tplvalues.render" -}}
{{- if typeIs "string" .value -}}
{{- tpl .value .context -}}
{{- else -}}
{{- tpl (.value | toYaml) .context -}}
{{- end -}}
{{- end -}}

{{/*
Collect unique secret names referenced in a secretFiles list.
Accepts either the chart root or a dict with {root, secretFiles}.
*/}}
{{- define "app.secretFileSecretNames" -}}
{{- $list := list -}}
{{- if and (kindIs "map" .) (hasKey . "secretFiles") -}}
  {{- $list = .secretFiles -}}
{{- else -}}
  {{- $list = .Values.secretFiles -}}
{{- end -}}
{{- $seen := dict -}}
{{- range $list -}}
  {{- $_ := set $seen .secretName true -}}
{{- end -}}
{{- keys $seen | sortAlpha | toJson -}}
{{- end -}}

{{/*
Shared container env block (used by both primary workload and migration Job).
Deduplicates keys with precedence: values.env > secretFiles > appkitDefaults.
Accepts either the chart root or a dict with {root, secretFiles}.
*/}}
{{- define "app.containerEnv" -}}
{{- $root := . -}}
{{- $secretFiles := list -}}
{{- if and (kindIs "map" .) (hasKey . "root") -}}
  {{- $root = .root -}}
  {{- if hasKey . "secretFiles" }}{{- $secretFiles = .secretFiles -}}{{- else }}{{- $secretFiles = $root.Values.secretFiles -}}{{- end -}}
{{- else -}}
  {{- $secretFiles = .Values.secretFiles -}}
{{- end -}}
{{- $envMap := dict -}}
{{- if $root.Values.appkitDefaults }}
  {{- $_ := set $envMap "SERVICE_NAME" (include "app.fullname" $root) -}}
  {{- if $root.Values.image.tag }}
    {{- $_ := set $envMap "SERVICE_VERSION" ($root.Values.image.tag | toString) -}}
  {{- else if $root.Values.image.digest }}
    {{- $_ := set $envMap "SERVICE_VERSION" ($root.Values.image.digest | toString) -}}
  {{- end }}
  {{- if include "app.portEnabled" (dict "root" $root "name" "http") }}
    {{- $_ := set $envMap "HTTP_PORT" ($root.Values.ports.http.port | toString) -}}
  {{- end }}
  {{- if include "app.portEnabled" (dict "root" $root "name" "grpc") }}
    {{- $_ := set $envMap "GRPC_PORT" ($root.Values.ports.grpc.port | toString) -}}
  {{- end }}
  {{- if include "app.portEnabled" (dict "root" $root "name" "httpInternal") }}
    {{- $_ := set $envMap "HTTP_INTERNAL_PORT" ($root.Values.ports.httpInternal.port | toString) -}}
  {{- end }}
  {{- if include "app.portEnabled" (dict "root" $root "name" "mcp") }}
    {{- $_ := set $envMap "MCP_ENABLED" "true" -}}
    {{- $_ := set $envMap "MCP_PORT" ($root.Values.ports.mcp.port | toString) -}}
  {{- end }}
  {{- if include "app.portEnabled" (dict "root" $root "name" "admin") }}
    {{- $_ := set $envMap "ADMIN_PORT" ($root.Values.ports.admin.port | toString) -}}
  {{- end }}
  {{- if $root.Values.lifecycle.shutdownTimeout }}
    {{- $_ := set $envMap "SHUTDOWN_TIMEOUT" ($root.Values.lifecycle.shutdownTimeout | toString) -}}
  {{- end }}
  {{- if $root.Values.lifecycle.shutdownDelay }}
    {{- $_ := set $envMap "SHUTDOWN_DELAY" ($root.Values.lifecycle.shutdownDelay | toString) -}}
  {{- end }}
  {{- $_ := set $envMap "OTEL_SERVICE_NAME" (include "app.fullname" $root) -}}
  {{- if $root.Values.otel.endpoint }}
    {{- $_ := set $envMap "OTEL_EXPORTER_OTLP_ENDPOINT" ($root.Values.otel.endpoint | toString) -}}
  {{- end }}
  {{- if $root.Values.otel.resourceAttributes }}
    {{- $_ := set $envMap "OTEL_RESOURCE_ATTRIBUTES" ($root.Values.otel.resourceAttributes | toString) -}}
  {{- end }}
{{- end }}
{{- range $secretFiles }}
  {{- $_ := set $envMap .env (printf "/var/run/secrets/app/%s/%s" .secretName .key) -}}
{{- end }}
{{- range $k, $v := $root.Values.env }}
  {{- $_ := set $envMap $k ($v | toString) -}}
{{- end }}
{{- range $k := keys $envMap | sortAlpha }}
- name: {{ $k }}
  value: {{ index $envMap $k | quote }}
{{- end }}
{{- end -}}

{{/*
Shared container envFrom block.
*/}}
{{- define "app.containerEnvFrom" -}}
{{- range .Values.envFromConfigMaps }}
{{- if typeIs "string" . }}
- configMapRef:
    name: {{ . }}
{{- else }}
- configMapRef:
    name: {{ .name }}
    {{- if hasKey . "optional" }}
    optional: {{ .optional }}
    {{- end }}
{{- end }}
{{- end }}
{{- range .Values.envFromSecrets }}
{{- if typeIs "string" . }}
- secretRef:
    name: {{ . }}
{{- else }}
- secretRef:
    name: {{ .name }}
    {{- if hasKey . "optional" }}
    optional: {{ .optional }}
    {{- end }}
{{- end }}
{{- end }}
{{- end -}}

{{/*
Shared secretFiles volumeMounts + extraVolumeMounts.
Accepts either the chart root or a dict with {root, secretFiles}.
*/}}
{{- define "app.volumeMounts" -}}
{{- $root := . -}}
{{- $secretFiles := list -}}
{{- if and (kindIs "map" .) (hasKey . "root") -}}
  {{- $root = .root -}}
  {{- if hasKey . "secretFiles" }}{{- $secretFiles = .secretFiles -}}{{- else }}{{- $secretFiles = $root.Values.secretFiles -}}{{- end -}}
{{- else -}}
  {{- $secretFiles = .Values.secretFiles -}}
{{- end -}}
{{- $secretNames := include "app.secretFileSecretNames" (dict "secretFiles" $secretFiles) | fromJsonArray -}}
{{- range $secretNames }}
- name: secret-{{ . | lower | replace "_" "-" | trunc 56 | trimSuffix "-" }}
  mountPath: {{ printf "/var/run/secrets/app/%s" . | quote }}
  readOnly: true
{{- end }}
{{- with $root.Values.extraVolumeMounts }}
{{ toYaml . }}
{{- end }}
{{- end -}}

{{/*
Shared secretFiles volumes + extraVolumes.
Accepts either the chart root or a dict with {root, secretFiles}.
*/}}
{{- define "app.volumes" -}}
{{- $root := . -}}
{{- $secretFiles := list -}}
{{- if and (kindIs "map" .) (hasKey . "root") -}}
  {{- $root = .root -}}
  {{- if hasKey . "secretFiles" }}{{- $secretFiles = .secretFiles -}}{{- else }}{{- $secretFiles = $root.Values.secretFiles -}}{{- end -}}
{{- else -}}
  {{- $secretFiles = .Values.secretFiles -}}
{{- end -}}
{{- $secretOptional := dict -}}
{{- range $secretFiles }}
  {{- if not (hasKey $secretOptional .secretName) }}
    {{- $_ := set $secretOptional .secretName (default false .optional) }}
  {{- else if not (default false .optional) }}
    {{- $_ := set $secretOptional .secretName false }}
  {{- end }}
{{- end }}
{{- $secretNames := include "app.secretFileSecretNames" (dict "secretFiles" $secretFiles) | fromJsonArray -}}
{{- range $secretNames }}
- name: secret-{{ . | lower | replace "_" "-" | trunc 56 | trimSuffix "-" }}
  secret:
    secretName: {{ . }}
    defaultMode: 0400
    items:
    {{- $secret := . }}
    {{- $keys := dict }}
    {{- range $secretFiles }}
    {{- if and (eq .secretName $secret) (not (hasKey $keys .key)) }}
    {{- $_ := set $keys .key true }}
      - key: {{ .key | quote }}
        path: {{ .key | quote }}
    {{- end }}
    {{- end }}
    {{- if index $secretOptional . }}
    optional: true
    {{- end }}
{{- end }}
{{- with $root.Values.extraVolumes }}
{{ toYaml . }}
{{- end }}
{{- end -}}

{{/* Both the router and NetworkPolicy must address the same port. */}}
{{- define "app.routePorts" -}}
{"public":"http","internal":"httpInternal","grpc":"grpc","mcp":"mcp"}
{{- end -}}
