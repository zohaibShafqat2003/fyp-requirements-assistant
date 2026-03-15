cd "C:\Users\adenj\OneDrive\Documents\fyp-requirements-assistant\apps\api"
& .\.venv\Scripts\python.exe -m pytest tests/test_dda_factory.py tests/test_af_gap_actions.py tests/test_dda_api.py --tb=short 2>&1 | Out-File -FilePath "fresh_results.txt" -Encoding utf8 -Force
Write-Host "Tests done, exit $LASTEXITCODE"
