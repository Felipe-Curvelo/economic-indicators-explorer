{{ config(tags=['pipeline_gate']) }}

-- Deliberate control-plane failure for the recovery exercise; no data changes.
SELECT 'requested_quality_failure' AS issue
WHERE {{ 'true' if var('force_quality_failure', false) else 'false' }}