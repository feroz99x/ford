# CAP RV UK Monthly Ingestion Sequence

> This document shows the major interactions in one scheduled run of the Monthly Ingestion DAG, from checking for new CAP data through loading BigQuery and sending the final status. The separately executed Schedule Refresh DAG is shown in the architecture diagram and is outside this sequence.

```mermaid
%%{init: {
	"theme": "base",
	"themeVariables": {
		"background": "#FFFFFF",
		"fontFamily": "Arial, sans-serif",
		"fontSize": "15px",
		"textColor": "#24313A",
		"actorBkg": "#E8F1FA",
		"actorBorder": "#205A8A",
		"actorTextColor": "#12344D",
		"actorLineColor": "#8A949C",
		"signalColor": "#5D6872",
		"signalTextColor": "#24313A",
		"labelBoxBkgColor": "#FFFFFF",
		"labelBoxBorderColor": "#30363D",
		"labelTextColor": "#24313A",
		"loopTextColor": "#24313A",
		"noteBkgColor": "#FFF8EC",
		"noteBorderColor": "#C98A2E",
		"noteTextColor": "#3D2A00",
		"activationBkgColor": "#EFF9F5",
		"activationBorderColor": "#167052"
	},
	"sequence": {
		"mirrorActors": false,
		"messageAlign": "center",
		"actorMargin": 55,
		"messageMargin": 35,
		"noteMargin": 12
	}
}}%%

sequenceDiagram
	autonumber
	participant AF as Monthly Ingestion DAG
	participant CAP as CAP HPI via DataPower
	participant GCS as Cloud Storage
	participant BQ as BigQuery
	participant EMAIL as PSER Email Relay
	actor DOWN as Downstream Consumers (TBD)

	Note over AF: Scheduled monthly run starts
	AF->>CAP: Check latest package publication
	CAP-->>AF: Return package metadata
	AF->>GCS: Compare with last successful publication

	opt New data is available
		AF->>CAP: Download 8 product packages in parallel
		CAP-->>AF: Return product ZIP files
		AF->>GCS: Store validated CSV files
		AF->>BQ: Load 8 staging tables and publish to main
		BQ-->>AF: Confirm successful publication
		AF->>GCS: Update publication watermark
	end

	Note over AF: No new data skips processing. Failed runs remove uploaded files.
	AF->>EMAIL: Send final run status
	Note over DOWN: Placeholder only. Consuming systems and access patterns are not yet defined.
```

## How to Read This Diagram

- **Participants across the top** are the major systems involved in the monthly run. The vertical dashed line below each participant represents that system throughout the sequence.
- **Time flows from top to bottom.** An interaction shown higher in the diagram happens before one shown lower down.
- **Numbered solid arrows** show requests, commands, or data operations initiated by Airflow.
- **Numbered dashed arrows** show information or confirmation returned to Airflow.
- **The dotted `opt` box represents optional behavior.** Everything inside it runs only when its `New data is available` condition is true. If the condition is false, Airflow skips the entire box and continues with the final status notification.
- **The notes provide outcome context.** No-new-data runs skip processing, failed runs remove uploaded files, and every normal run ends with a final status notification.
- **Parallel work is summarized in the labels.** The eight product downloads run concurrently, followed by eight concurrent BigQuery staging loads; the diagram does not expand them into separate lines.
- **Downstream Consumers (TBD) is a placeholder.** Its actor shape marks the expected downstream boundary, but no arrow is shown because the consuming systems and their BigQuery access patterns are not defined in this repository.

## Flow Summary

1. Airflow checks CAP for the latest publication and compares it with the last successful publication recorded in Cloud Storage.
2. When new data exists, eight product tasks download, validate, and store their files concurrently.
3. After every product file is stored successfully, BigQuery loads eight staging tables and publishes them to the permanent main tables in one transaction.
4. BigQuery confirms that publication completed successfully.
5. Airflow updates the watermark after success, or removes files from the failed run when processing fails.
6. Airflow sends one final success, failure, or no-new-data notification through the PSER relay.