$data = Get-Content "docs/debug/SPRINT5_BASELINE_BUSINESS_ANALYZE_STATE_9426ac8d.generated.json" -Raw | ConvertFrom-Json
$state = $data.state
$diff = Get-Content "docs/debug/SPRINT5_BASELINE_BUSINESS_ANALYZE_DIFF_9426ac8d.generated.json" -Raw | ConvertFrom-Json
$rag = Get-Content "docs/debug/SPRINT5_BASELINE_BUSINESS_ANALYZE_RAG_9426ac8d.generated.json" -Raw | ConvertFrom-Json

Write-Host "--- STATE ---"
Write-Host "Count: $($state.stories.Count)"
Write-Host "Personas: $(($state.stories.persona | Select -Unique) -join ', ')"
Write-Host "Journeys: $(($state.stories.journey | Select -Unique) -join ', ')"
$state.stories | Group persona | Select Name, Count | ft -HideTableHeaders | out-string | write-host
$state.stories | Group journey | Select Name, Count | ft -HideTableHeaders | out-string | write-host
$state.stories.title | Select -First 10 | out-string | write-host
$state.stories | Select -First 5 | % { Write-Host "T: $(.title)"; $_.acceptance_criteria | % { Write-Host " - $PSItem" } }

Write-Host "--- DIFF ---"
Write-Host "Fields: $($diff.changed_fields -join ', ')"
Write-Host "Prev: $($diff.previous_node)"

Write-Host "--- RAG ---"
Write-Host "Hits: $($rag.hits.Count)"
Write-Host "IDs: $(($rag.hits.id | Select -First 8) -join ', ')"
