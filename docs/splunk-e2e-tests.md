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

## Setting the two repository secrets

The job runs on pushes to `main` and on manual dispatch, and only when both
secrets are set. Without them the `Precheck secrets` job names the missing
secret in a warning and in the run summary, and the Splunk job is skipped.

Both values are used only inside the throwaway CI container. Do not reuse a
password or token from any real Splunk instance.

1. Open <https://github.com/fenre/splunk-monitoring-use-cases/settings/secrets/actions>
   (Settings → Secrets and variables → Actions) and choose
   **New repository secret**.
2. Name: `UC_TEST_SPLUNK_PASSWORD`. Value: a new random password of letters and
   digits only, at least 8 characters (Splunk's minimum). The health check
   passes it through a shell, so leave out spaces, quotes and `$`. To make one:

   ```bash
   openssl rand -hex 16
   ```

3. Choose **New repository secret** again. Name: `UC_TEST_HEC_TOKEN`. Value: a
   new GUID (Splunk requires HEC tokens in GUID form). To make one:

   ```bash
   python3 -c "import uuid; print(uuid.uuid4())"
   ```

The same with the GitHub CLI, run by a repository admin:

```bash
gh secret set UC_TEST_SPLUNK_PASSWORD --repo fenre/splunk-monitoring-use-cases --body "$(openssl rand -hex 16)"
gh secret set UC_TEST_HEC_TOKEN --repo fenre/splunk-monitoring-use-cases --body "$(python3 -c 'import uuid; print(uuid.uuid4())')"
```

Then start a run: Actions → CI → **Run workflow** on `main`. The optional
`uc_filter` input takes a glob on sample directory names, for example
`UC-1.*`.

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
