# Swan Drive --- Lambda Phase 1A--1E Implementation Guide
**Beginner-friendly implementation plan**
This guide explains how to add on-demand EC2 startup to the existing Swan Drive deployment, then connect it to the React frontend and add automatic idle shutdown.
The plan keeps the existing stack:
-   Vercel + React + MUI frontend
-   AWS Lambda with a Function URL
-   Existing AWS EC2 instance
-   Existing FastAPI backend and Docker containers
-   Existing Upstash Redis
-   Existing systemd / Ubuntu environment
No Cloudflare, OTP, access code, new database, or new hosting platform is required.
> **Important:** A public, unauthenticated Lambda Function URL can be called directly by anyone or by bots. CORS does not prevent this. The guide includes rate limiting and safeguards, but a public endpoint cannot be guaranteed bot-proof. Monitor Lambda invocations and AWS costs during the beta.
------------------------------------------------------------------------
## 0. Understand the complete flow
1.  A visitor opens `swandrive.me`.
2.  React waits about 3 seconds, then displays a small startup dialog.
3.  If the visitor chooses **Not now**, the dialog closes.
4.  If the visitor later clicks **Login** or **Register** while the backend is unavailable, show the same dialog again.
5.  The visitor clicks **Start Server**.
6.  React sends a request to the Lambda Function URL.
7.  Lambda checks the EC2 state and starts the existing instance if needed.
8.  React checks the existing FastAPI health endpoint until it is ready.
9.  The visitor continues to Login or Register. 10. When there has been no genuine application activity for 30 minutes, the idle checker requests a graceful EC2 shutdown---unless protected work is still running.
**Important distinction:** Lambda starts EC2; it does not make Ubuntu, Docker, or FastAPI boot faster. The visitor's wait ends only when FastAPI is ready.
------------------------------------------------------------------------
# Phase 1A --- Create Lambda and its IAM role
## 1A.1 Before opening AWS Console
Collect these details:
-   AWS Region where your existing EC2 instance runs (for example, `ap-south-1`).
-   EC2 instance ID (starts with `i-`, visible in EC2 → Instances).
-   Your frontend origin: `https://swandrive.me`.
-   Your API health-check URL, for example `https://api.swandrive.me/system/ping` (confirm the actual route in your project).
Do not share AWS access keys, passwords, or secret values in frontend code or in GitHub.
## 1A.2 Create the Lambda execution role
1.  Sign in to the **AWS Management Console**.
2.  Search for **IAM** and open it.
3.  In the left menu, select **Roles**.
4.  Select **Create role**.
5.  For **Trusted entity type**, choose **AWS service**.
6.  For **Use case**, choose **Lambda**.
7.  Select **Next**.
8.  Do not attach broad policies such as `AdministratorAccess` or `AmazonEC2FullAccess`.
9.  Continue to the role name step. 10. Enter a clear name, such as `SwanDrive-Lambda-StartEC2-Role`. 11. Create the role.
This role lets the Lambda function call AWS APIs. It is separate from your EC2 instance role.
## 1A.3 Add a least-privilege IAM policy
1.  Open the new role in IAM → Roles.
2.  Open the **Permissions** tab.
3.  Choose **Add permissions → Create inline policy**.
4.  Select the **JSON** policy editor.
5.  Replace the sample policy with the following.
6.  Replace `REGION`, `ACCOUNT_ID`, and `INSTANCE_ID` with your actual values.
7.  Choose **Next**.
8.  Name it `SwanDrive-Start-Specific-EC2`.
9.  Create the policy.
``` json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DescribeEC2InstanceState",
      "Effect": "Allow",
      "Action": "ec2:DescribeInstances",
      "Resource": "*"
    },
    {
      "Sid": "StartOnlySwanDriveInstance",
      "Effect": "Allow",
      "Action": "ec2:StartInstances",
      "Resource": "arn:aws:ec2:REGION:ACCOUNT_ID:instance/INSTANCE_ID"
    }
  ]
}
```
**Why are there two permissions?**
-   `DescribeInstances` lets Lambda check whether your instance is stopped, starting, or already running. AWS requires `Resource: "*"` for this describe action.
-   `StartInstances` is restricted to the one EC2 instance ARN you specify.
Do not add `StopInstances` to this role. Phase 1A only needs to start EC2. Keep shutdown permissions separate if you later decide to automate shutdown through AWS APIs.
## 1A.4 Create the Lambda function
1.  Search for **Lambda** in AWS Console.
2.  Confirm the console is in the same AWS Region as your EC2 instance.
3.  Select **Create function**.
4.  Choose **Author from scratch**.
5.  Function name: `swandrive-ec2-wakeup`.
6.  Runtime: **Python 3.12** (or a currently supported Python runtime shown in your console).
7.  Architecture: keep the default `x86_64`.
8.  Under **Permissions**, choose **Use an existing role**.
9.  Select `SwanDrive-Lambda-StartEC2-Role`. 10. Select **Create function**.
## 1A.5 Configure Lambda environment variables
1.  Open the Lambda function.
2.  Go to **Configuration → Environment variables**.
3.  Choose **Edit → Add environment variable**.
4.  Add:
  Key             Value --------------- --------------------------------------- `INSTANCE_ID`   Your existing EC2 instance ID `AWS_REGION`    Your EC2 Region, such as `ap-south-1`
5.  Save.
Do not put AWS access keys in environment variables. Lambda uses its execution role automatically.
## 1A.6 Add the initial Python handler
Open the **Code** tab and replace the starter code with this minimal handler:
``` python
import json
import os
import boto3
from botocore.exceptions import ClientError
REGION = os.environ["AWS_REGION"]
INSTANCE_ID = os.environ["INSTANCE_ID"]
ec2 = boto3.client("ec2", region_name=REGION)
def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json"
        },
        "body": json.dumps(body)
    }
def lambda_handler(event, context):
    # Accept POST requests only.
    method = event.get("requestContext", {}).get("http", {}).get("method")
    if method != "POST":
        return response(405, {"status": "method_not_allowed"})
    try:
        result = ec2.describe_instances(
            InstanceIds=[INSTANCE_ID]
        )
        instance = result["Reservations"][0]["Instances"][0]
        state = instance["State"]["Name"]
        if state == "running":
            return response(200, {"status": "running"})
        if state in ("pending", "stopping"):
            return response(202, {"status": "starting"})
        if state == "stopped":
            ec2.start_instances(InstanceIds=[INSTANCE_ID])
            return response(202, {"status": "starting"})
        return response(
            409,
            {"status": "not_startable", "ec2_state": state}
        )
    except ClientError:
        print("AWS EC2 operation failed")
        return response(500, {"status": "start_failed"})
```
Choose **Deploy**.
This is a starting implementation, not the final public-beta security layer. It intentionally does not return AWS error details to visitors.
## 1A.7 Test Lambda inside AWS Console
1.  In Lambda, open the **Test** tab.
2.  Create a test event.
3.  Use an event with a POST method:
``` json
{
  "requestContext": {
    "http": {
      "method": "POST"
    }
  }
}
```
4.  Save and run the test.
5.  Check the response.
Expected responses:
-   EC2 already running: `200` and `{"status": "running"}`.
-   EC2 stopped: `202` and `{"status": "starting"}`.
-   EC2 starting: `202` and `{"status": "starting"}`.
If you get `AccessDenied`, check that the Lambda function is using the correct execution role and that the policy ARN contains the correct Region, account ID, and instance ID.
**Do not continue until this test works.**
## 1A.8 Create the Lambda Function URL
1.  In the Lambda function, open **Configuration**.
2.  Select **Function URL**.
3.  Choose **Create function URL**.
4.  Auth type: **NONE** (this is needed for the no-login public-beta experience).
5.  Configure CORS: -   Allowed origin: `https://swandrive.me` -   Allowed methods: `POST` -   Allowed headers: `content-type`
6.  Create the Function URL.
7.  Copy the URL and keep it for the frontend configuration.
If you also use `www.swandrive.me`, add that exact origin too, if required.
**Security note:** Function URL auth `NONE` makes the URL publicly callable. CORS only controls browser access; it does not stop scripts, bots, curl, or direct HTTP requests. Do not treat CORS as authentication or bot protection.
## 1A.9 Test the Function URL
From your own computer, send a POST request (replace the URL):
``` bash
curl -i -X POST "YOUR_LAMBDA_FUNCTION_URL" \
  -H "Content-Type: application/json" \
  -d '{}'
```
Check the Lambda response and EC2 state in the AWS Console.
Test these cases:
-   EC2 stopped → it should begin starting.
-   EC2 pending → it should report starting, not send repeated start commands.
-   EC2 running → it should report running.
Do not repeatedly run this test against a live instance unnecessarily.
------------------------------------------------------------------------
# Phase 1B --- Add the React startup dialog
## 1B.1 Agree on the dialog behavior
Implement this behavior in the existing React + MUI frontend:
-   On the landing page, wait approximately 3 seconds before showing the dialog.
-   First check whether the FastAPI health endpoint is already responding. If it is healthy, do not show the sleeping-server dialog.
-   If the visitor closes the dialog or chooses **Not now**, dismiss it for that page visit.
-   If the visitor later clicks Login or Register and the backend is unavailable, show the same dialog again.
-   Clicking **Start Server** calls the Lambda Function URL.
-   Disable the button while the wake request is being submitted to avoid accidental repeated clicks.
-   Show a clear loading state, such as "Starting Swan Drive...".
-   Do not show a raw network error or AWS error to visitors.
Suggested dialog copy:
**Swan Drive is getting ready**
"Our server may be sleeping to reduce hosting costs. Start it now. This usually takes a little time."
Button: **Start Server**
Secondary action: **Not now**
## 1B.2 Frontend configuration
Store the Function URL in a Vite environment variable, for example:
``` env
VITE_EC2_WAKE_URL=https://YOUR_FUNCTION_URL
```
Use the actual URL created in Phase 1A.
Remember:
-   Vite variables are included in the browser bundle.
-   The Function URL is public by design in this plan.
-   Never store AWS credentials, IAM keys, or private secrets in `VITE_` variables.
-   Add the local `.env` file to `.gitignore` if it contains environment-specific configuration.
## 1B.3 Frontend implementation requirements
Ask your coding assistant to inspect the existing project before editing. It should:
1.  Find the existing landing page, Login and Register actions, API base URL, and health-check route.
2.  Reuse the existing MUI dialog and theme conventions.
3.  Add the popup without changing authentication or backend business logic.
4.  Keep the Login and Register flows intact.
5.  Add a reusable wake-up function so the same behavior is used by the landing page and Login/Register.
6.  Handle network errors, loading states, and repeated clicks.
7.  Avoid a full-page reload.
Do not assume the health endpoint path. Confirm the actual existing FastAPI route first.
------------------------------------------------------------------------
# Phase 1C --- Wait until FastAPI is ready
EC2 reaching the `running` state does not mean Swan Drive is ready. Ubuntu, Docker, and FastAPI still need to start.
## 1C.1 Use the existing health endpoint
Use the existing FastAPI health endpoint, for example:
`https://api.swandrive.me/system/ping`
Confirm that it returns a successful HTTP response only when the API is actually ready.
## 1C.2 Poll for readiness
After Lambda returns `starting`:
1.  React begins checking the health endpoint.
2.  Check approximately every 2--3 seconds.
3.  Give each health request a short timeout, such as 3 seconds.
4.  Continue for a reasonable maximum period, such as 150 seconds.
5.  When the health endpoint returns success, stop polling.
6.  Continue the visitor's intended action (Login or Register).
7.  If the timeout is reached, show a friendly message and a **Try again** button.
Do not call Lambda on every polling attempt. Call Lambda once for the wake request, then poll FastAPI separately.
## 1C.3 Handle common cases
  Situation                             Expected frontend behavior ------------------------------------- -------------------------------- EC2 already running and API healthy   Continue immediately EC2 stopped                           Show starting message and poll EC2 already starting                  Continue polling Lambda request fails                  Show retry message API takes longer than expected        Keep a clear retry option Visitor closes dialog                 Do not start EC2
The visitor should never need to understand EC2 states.
------------------------------------------------------------------------
# Phase 1D --- Stop EC2 after 30 minutes of inactivity
This phase needs extra care. A careless idle shutdown can interrupt uploads, document indexing, AI requests, or other visitors.
## 1D.1 Define what counts as activity
Use **genuine backend activity**, not page views alone.
Examples of activity:
-   Authenticated API requests.
-   File uploads and downloads.
-   Document processing and indexing.
-   AI requests and streaming responses.
-   Other meaningful application operations.
Avoid refreshing the idle timer for health-check polling. Otherwise, the frontend's readiness checks could keep the instance awake.
## 1D.2 Track activity in existing Upstash Redis
Add a backend helper that updates a Redis key such as:
`swandrive:last_activity`
Store a timestamp whenever a meaningful request or job begins.
Use the existing Upstash Redis connection and credentials on the backend. Never expose Redis credentials to React.
For long-running work, also track active jobs separately. Examples include:
-   File upload in progress.
-   Document indexing in progress.
-   AI response stream in progress.
Ensure jobs clear their active status when they finish or fail. Use a safe expiry/heartbeat strategy so a crashed worker does not leave a permanent active-job flag.
## 1D.3 Add a shutdown checker on EC2
Run a small script every 5 minutes using a systemd timer or cron.
The checker should:
1.  Read the last meaningful activity timestamp from Redis.
2.  Check whether at least 30 minutes have passed.
3.  Check whether any protected background job is still active.
4.  Check whether the server has completed its minimum startup grace period.
5.  If activity is recent, do nothing.
6.  If work is active, do nothing.
7.  If all shutdown conditions are satisfied, request a graceful OS shutdown.
**Important:** Use a lock or another concurrency safeguard so two checker runs cannot trigger shutdown at the same time.
## 1D.4 Configure EC2 shutdown behavior
For an instance that should become **stopped** (not terminated) after an OS shutdown, set its instance-initiated shutdown behavior to `stop`.
In AWS Console:
1.  Open **EC2 → Instances**.
2.  Select your Swan Drive instance.
3.  Open **Actions → Instance settings → Change shutdown behavior** (the exact menu wording may vary).
4.  Select **Stop**.
5.  Save.
Verify this behavior during a maintenance test before relying on it.
Do not assume that a Linux shutdown command always stops EC2; verify the instance state becomes `stopped`.
## 1D.5 Keep the idle checker safe
Before enabling automatic shutdown, test these cases:
-   No visitors for 30 minutes.
-   A visitor is actively using the app.
-   A document is indexing.
-   An AI response is streaming.
-   A file upload is in progress.
-   Redis is unavailable.
-   The checker runs twice.
**Fail safe:** If Redis cannot be reached or the activity state is unclear, do not shut down EC2. Log the problem and try again later.
Do not put AWS access keys on EC2. With the OS shutdown behavior set to `stop`, the instance can shut itself down without AWS API credentials.
------------------------------------------------------------------------
# Phase 1E --- Public-beta testing and rollout
Do not enable everything for all visitors at once. Test each stage.
## 1E.1 Test Lambda and EC2
-   [ ] Lambda can start only the intended EC2 instance.
-   [ ] Lambda reports `running` when EC2 is already running.
-   [ ] Lambda handles `pending` without errors.
-   [ ] Invalid HTTP methods are rejected.
-   [ ] No AWS credentials are present in frontend files.
## 1E.2 Test the visitor experience
-   [ ] Popup appears after approximately 3 seconds when the API is unavailable.
-   [ ] Popup does not appear when the API is already healthy.
-   [ ] Closing the popup does not start EC2.
-   [ ] Login click shows the popup if the backend is sleeping.
-   [ ] Register click shows the popup if the backend is sleeping.
-   [ ] Start Server triggers one wake request.
-   [ ] Loading state is understandable to non-technical visitors.
-   [ ] Login/Register continues after the API becomes ready.
-   [ ] Retry works if startup takes longer than expected.
## 1E.3 Test abuse and repeated requests
A public Function URL can be called directly, even without opening your website.
-   [ ] Add rate limiting before public launch.
-   [ ] Limit repeated wake requests by source IP using the existing Redis service or another suitable existing mechanism.
-   [ ] Add a global cooldown so repeated requests do not repeatedly invoke EC2 start operations.
-   [ ] Return generic errors; do not reveal AWS details.
-   [ ] Monitor Lambda invocation count, errors, duration, and AWS billing.
-   [ ] Set an AWS Budget alert for cost visibility.
Rate limiting reduces abuse but is not perfect bot protection. Distributed requests can use many IP addresses. A public no-login endpoint cannot guarantee that only genuine human visitors will invoke it.
## 1E.4 Test automatic shutdown
-   [ ] Activity updates the Redis timestamp.
-   [ ] Health polling does not count as user activity.
-   [ ] Active indexing prevents shutdown.
-   [ ] Active uploads and AI streams prevent shutdown.
-   [ ] 30 minutes of inactivity allows shutdown.
-   [ ] Redis failure prevents shutdown.
-   [ ] EC2 reaches the `stopped` state after graceful shutdown.
-   [ ] A later Start Server request starts the same instance again.
## 1E.5 Rollout order
Recommended order:
1.  Deploy and test Lambda manually while keeping the current EC2 schedule.
2.  Deploy the React dialog and test with EC2 already running.
3.  Test a real stopped-to-ready startup.
4.  Add rate limiting and monitor public endpoint traffic.
5.  Implement and test the 30-minute idle checker.
6.  Only after successful tests, adjust or remove the old fixed EC2 schedule.
Keep a manual AWS Console start option as a fallback.
------------------------------------------------------------------------
# Important AWS cost and reliability notes
-   EC2 compute billing stops when the instance is stopped, but EBS volumes and other resources can continue to incur charges.
-   Your RDS database continues to incur charges while it is running. This plan does not stop RDS.
-   S3, Elastic IP/public IPv4, data transfer, and other services may have separate charges depending on your configuration and usage.
-   A stopped EC2 instance may receive a different public IPv4 address after restart if you do not use a stable address. Confirm that your existing API DNS points to a stable Elastic IP or another stable endpoint.
-   The Lambda Function URL is not a private endpoint. Anyone who obtains it can attempt to invoke it.
-   Do not promise a fixed startup time. Measure real startup times and show an honest message to visitors.
-   Do not implement hibernation or relaunch the existing EC2 instance as part of this first phase.
------------------------------------------------------------------------
# Completion checklist
The Phase 1 implementation is complete when:
-   [ ] A visitor can request startup with one click.
-   [ ] Lambda starts the existing EC2 instance.
-   [ ] React waits for FastAPI readiness before continuing.
-   [ ] Login and Register work when EC2 is initially stopped.
-   [ ] Repeated wake requests do not cause repeated start operations.
-   [ ] Public endpoint rate limiting is active.
-   [ ] Genuine backend activity updates Redis.
-   [ ] Active work prevents idle shutdown.
-   [ ] EC2 stops after 30 minutes of genuine inactivity.
-   [ ] A later visitor can wake the same EC2 instance again.
-   [ ] AWS costs and Lambda activity are monitored.
**Recommended implementation rule:** Complete and verify one phase before starting the next. Do not combine the first Lambda deployment, frontend changes, and automatic shutdown into one large untested change.
