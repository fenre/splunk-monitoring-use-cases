# Testing use cases against Splunk Enterprise

The `Run against Splunk Enterprise` job (`splunk-e2e` in
[`.github/workflows/ci.yml`](../.github/workflows/ci.yml)) starts a
`splunk/splunk:10.6.2.5` container with no add-ons, sends each
`samples/UC-<id>/positive.log` and `negative.log` to it over HEC, runs the use
case's SPL and checks the result against `expected` in the sample's
`manifest.yaml`.

A use case is shown as **tested against sample data: yes** only when
[`data/sample-test-results.json`](../data/sample-test-results.json) records a
passing run and the SPL and sample files have not changed since. Each record
carries a fingerprint of the SPL and the three sample files; editing either
turns the use case back to "no" until it passes again.

## Nothing to set up

The job runs only when someone starts it by hand (Actions → CI →
**Run workflow** on `main`); it is not part of the build or of any push or pull
request. There is no shared or long-lived Splunk instance
and no repository secret. Each run starts its own throwaway container, makes up
a random admin password and HEC token for it, masks both in the log, and
discards everything when the run ends. The optional `uc_filter` input takes a
glob on sample directory names, for example `UC-1.*`.

## Reading a run

The run summary shows how many use cases passed. The job fails only when a use
case that `data/sample-test-results.json` records as passing fails now; other
failures are listed but do not fail the job, because most samples need an
add-on's field extractions that the bare container does not have.

To record new results, download the `junit-splunk-e2e` artifact, copy its
`sample-test-results.json` over `data/sample-test-results.json`, rebuild
(`make build`) and commit. The site, the per-UC JSON and the README count then
follow the file.

## Running it locally

With Docker and a throwaway password and token in your shell:

```bash
docker run -d --name splunk -p 8088:8088 -p 8089:8089 \
  -e SPLUNK_START_ARGS=--accept-license \
  -e SPLUNK_GENERAL_TERMS=--accept-sgt-current-at-splunk-com \
  -e SPLUNK_PASSWORD="$SPLUNK_PASSWORD" \
  splunk/splunk:10.6.2.5
```

Wait until `curl -ksf -u "admin:$SPLUNK_PASSWORD" https://localhost:8089/services/server/info`
succeeds, create the indexes and HEC token as the `Create indexes and HEC token`
step does, build the catalog (`make build`), then:

```bash
SPLUNK_PASSWORD=... SPLUNK_HEC_TOKEN=... python3 scripts/run_uc_tests.py \
  --results data/sample-test-results.json \
  --environment "local splunk/splunk:10.6.2.5 container, no add-ons"
```
