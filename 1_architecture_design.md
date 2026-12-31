# Document Summarization Pipeline on AWS: Architecture Design
 
## Assumptions
 
- Users upload PDF, DOCX or TXT files, typically about 10 pages, and some PDFs are scans.
- A summary within a minute or so is acceptable, so the user does not wait on an open request.
- Traffic is low and uneven, so nothing should cost money while idle.
 
## Overview
 
The design is a serverless, event-driven pipeline. A document lands in **Amazon S3**, **AWS Step Functions** extracts its text, **Claude Haiku 5.5 on Amazon Bedrock** summarizes it, and the user fetches the result through an API.
 
## Services
 
| Service | Role | Why this one |
| --- | --- | --- |
| **Amazon S3** | Document storage | It is durable, cheap for large files, and emits an event on each upload. Presigned URLs let the browser upload straight to S3, so files never pass through the API. Extracted text and summaries sit under separate prefixes, with lifecycle rules to delete old files. |
| **Amazon DynamoDB** | Status and metadata | The app only needs lookups by document ID: status, owner, summary location and token counts. A key-value table does that without a relational database to run. |
| **AWS Lambda**, with **Amazon Textract** for scans | Processing | Validation, text extraction and chunking are short jobs that fit Lambda's 15-minute limit. Textract is called only when a PDF has no text layer, because OCR adds time and cost per page. |
| **Amazon Bedrock** | Model inference | It offers several model families behind one API with no GPUs to manage, and access is controlled with IAM. SageMaker would make sense for hosting a custom model, but a standing endpoint costs money while idle. |
| **AWS Step Functions**, started by **Amazon EventBridge** | Orchestration | The flow has branches (scan or not, short or long), retries and parallel chunks. Step Functions expresses these as a visible state machine, whereas chained Lambdas would hide them in code. It also calls Bedrock directly. |
| **Amazon API Gateway** | API | It provides the two endpoints the client needs: request an upload URL and fetch a summary. It handles authentication and throttling before any code runs. |
 


 
## Data Flow:


![Data flow of the document summarization pipeline: upload to S3, Step Functions workflow for validation, extraction or OCR, and summarization, then results stored and returned to the user](image.png)



## Model Selections:

### Observations and Recommendations
- Deep reasoning not required -> model needs to read carefully and restate what is on the page.
- Summarization -> Input Heavy -> Low Input Price matters
- Context Window -> Large enough so that a typical document fits in one call
- Structured output required (eg. summary, key_points, action_items)


Optimal Model Choice - Claude Haiku 5.5
- Priced - 0.10$ per million input tokens and 0.50$ per million output tokens
- Context Window -> 1M
- Supports structured outputs

## Cost & Performance Trade-offs
Trade-off 1: process on upload or in batches

Decision: Users expect a summary soon after uploading, and a heavy batch would make them wait for hours. Synchronous processes would be simpler but a OCR processing and long documents can outlast an API timeout. (Batch inference is not supported for Haiku 5.5 on bedrock, which would mean changing models)

Trade-off 2: small model or large model
Decision: use Haiku 5.5 by default, and move to Sonnet 5.6 only where testing shows a need. (some nuance on complex documents may be skipped if haiku 5.5 is used. Any thinking tokens are billed as output, so effort is kept low.)