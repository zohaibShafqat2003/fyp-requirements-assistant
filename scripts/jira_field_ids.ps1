param(
    [Parameter(Mandatory = $true)]
    [string]$Domain,

    [Parameter(Mandatory = $true)]
    [string]$Email,

    [Parameter(Mandatory = $true)]
    [string]$ApiToken,

    [Parameter(Mandatory = $true)]
    [string]$ProjectKey,

    [Parameter(Mandatory = $true)]
    [string]$IssueTypeName
)

$ErrorActionPreference = "Stop"

function New-BasicAuthHeader {
    param(
        [string]$User,
        [string]$Token
    )

    $pair = "{0}:{1}" -f $User, $Token
    $bytes = [Text.Encoding]::ASCII.GetBytes($pair)
    $base64 = [Convert]::ToBase64String($bytes)
    return @{ Authorization = "Basic $base64"; Accept = "application/json" }
}

function Invoke-JiraGet {
    param(
        [string]$Uri,
        [hashtable]$Headers
    )

    return Invoke-RestMethod -Uri $Uri -Headers $Headers -Method Get
}

$domainClean = $Domain.Trim().TrimEnd("/")
$baseUrl = if ($domainClean -match '^https?://') { $domainClean } else { "https://$domainClean" }
$headers = New-BasicAuthHeader -User $Email -Token $ApiToken

$fieldToEnv = [ordered]@{
    "Acceptance Criteria" = "JIRA_CF_ACCEPTANCE_CRITERIA"
    "Persona"             = "JIRA_CF_PERSONA"
    "Journey"             = "JIRA_CF_JOURNEY"
    "Objective"           = "JIRA_CF_OBJECTIVE"
    "Run ID"              = "JIRA_CF_RUN_ID"
    "Story ID"            = "JIRA_CF_STORY_ID"
    "External Sync Key"   = "JIRA_CF_EXTERNAL_SYNC_KEY"
    "Artifact Link"       = "JIRA_CF_ARTIFACT_LINK"
    "RAG Evidence IDs"    = "JIRA_CF_RAG_EVIDENCE_IDS"
}

Write-Host "Fetching create metadata for project '$ProjectKey' and issue type '$IssueTypeName'..." -ForegroundColor Cyan
$createMetaUrl = "$baseUrl/rest/api/3/issue/createmeta?projectKeys=$([uri]::EscapeDataString($ProjectKey))&issuetypeNames=$([uri]::EscapeDataString($IssueTypeName))&expand=projects.issuetypes.fields"
$createMeta = Invoke-JiraGet -Uri $createMetaUrl -Headers $headers

$allowedFields = @{}
if ($createMeta.projects -and $createMeta.projects.Count -gt 0) {
    $issueTypes = $createMeta.projects[0].issuetypes
    if ($issueTypes -and $issueTypes.Count -gt 0) {
        $fieldsObj = $issueTypes[0].fields
        if ($fieldsObj) {
            $fieldsObj.PSObject.Properties | ForEach-Object {
                $allowedFields[$_.Name] = $true
            }
        }
    }
}

if ($allowedFields.Count -eq 0) {
    Write-Warning "No create metadata fields returned for this project/issue type. Check permissions or issue type name."
}

$results = @()

foreach ($fieldName in $fieldToEnv.Keys) {
    $query = [uri]::EscapeDataString($fieldName)
    $searchUrl = "$baseUrl/rest/api/3/field/search?query=$query"

    $search = Invoke-JiraGet -Uri $searchUrl -Headers $headers
    $exact = $null
    if ($search.values) {
        $exact = $search.values | Where-Object { $_.name -eq $fieldName } | Select-Object -First 1
        if (-not $exact) {
            $exact = $search.values | Select-Object -First 1
        }
    }

    if (-not $exact) {
        $results += [pscustomobject]@{
            FieldName      = $fieldName
            EnvVar         = $fieldToEnv[$fieldName]
            FieldId        = "NOT_FOUND"
            InCreateMeta   = "NO"
            Status         = "Missing"
        }
        continue
    }

    $fieldId = [string]$exact.id
    $inCreateMeta = if ($allowedFields.ContainsKey($fieldId)) { "YES" } else { "NO" }
    $status = if ($inCreateMeta -eq "YES") { "Ready" } else { "Found but not in create context" }

    $results += [pscustomobject]@{
        FieldName      = $fieldName
        EnvVar         = $fieldToEnv[$fieldName]
        FieldId        = $fieldId
        InCreateMeta   = $inCreateMeta
        Status         = $status
    }
}

Write-Host ""
Write-Host "Field Resolution" -ForegroundColor Green
$results | Format-Table -AutoSize

Write-Host ""
Write-Host "Environment Variables (copy into your API session)" -ForegroundColor Green
foreach ($row in $results) {
    if ($row.FieldId -ne "NOT_FOUND") {
        Write-Output ('$env:{0}="{1}"' -f $row.EnvVar, $row.FieldId)
    }
}

Write-Host ""
Write-Host "Tip: Any row with InCreateMeta=NO needs Jira context/screen configuration for this project and issue type." -ForegroundColor Yellow