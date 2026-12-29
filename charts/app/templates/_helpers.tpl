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
backstage.io/kubernetes-id: {{ default (include "app.fullname" .) .Values.backstage.kubernetesId | quote }}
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
{{- $repo -}}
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
Shared container env block (used by both Deployment/Rollout and PreSync Migration Job).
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
{{- if $root.Values.appkitDefaults }}
- name: SERVICE_NAME
  value: {{ include "app.fullname" $root | quote }}
{{- if $root.Values.image.tag }}
- name: SERVICE_VERSION
  value: {{ $root.Values.image.tag | quote }}
{{- else if $root.Values.image.digest }}
- name: SERVICE_VERSION
  value: {{ $root.Values.image.digest | quote }}
{{- end }}
{{- if $root.Values.ports.http.enabled }}
- name: HTTP_PORT
  value: {{ $root.Values.ports.http.port | quote }}
{{- end }}
{{- if $root.Values.ports.grpc.enabled }}
- name: GRPC_PORT
  value: {{ $root.Values.ports.grpc.port | quote }}
{{- end }}
{{- if $root.Values.ports.httpInternal.enabled }}
- name: HTTP_INTERNAL_PORT
  value: {{ $root.Values.ports.httpInternal.port | quote }}
{{- end }}
{{- if $root.Values.ports.mcp.enabled }}
- name: MCP_ENABLED
  value: "true"
- name: MCP_PORT
  value: {{ $root.Values.ports.mcp.port | quote }}
{{- end }}
{{- if $root.Values.ports.admin.enabled }}
- name: ADMIN_PORT
  value: {{ $root.Values.ports.admin.port | quote }}
{{- end }}
{{- if $root.Values.lifecycle.shutdownTimeout }}
- name: SHUTDOWN_TIMEOUT
  value: {{ $root.Values.lifecycle.shutdownTimeout | quote }}
{{- end }}
{{- if $root.Values.lifecycle.shutdownDelay }}
- name: SHUTDOWN_DELAY
  value: {{ $root.Values.lifecycle.shutdownDelay | quote }}
{{- end }}
- name: OTEL_SERVICE_NAME
  value: {{ include "app.fullname" $root | quote }}
{{- if $root.Values.otel.endpoint }}
- name: OTEL_EXPORTER_OTLP_ENDPOINT
  value: {{ $root.Values.otel.endpoint | quote }}
{{- end }}
{{- if $root.Values.otel.resourceAttributes }}
- name: OTEL_RESOURCE_ATTRIBUTES
  value: {{ $root.Values.otel.resourceAttributes | quote }}
{{- end }}
{{- end }}
{{- range $secretFiles }}
- name: {{ .env }}
  value: {{ printf "/var/run/secrets/app/%s/%s" .secretName .key | quote }}
{{- end }}
{{- range $k := keys $root.Values.env | sortAlpha }}
- name: {{ $k }}
  value: {{ index $root.Values.env $k | toString | quote }}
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
