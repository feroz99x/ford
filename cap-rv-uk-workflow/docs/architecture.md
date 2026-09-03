# CAP RV UK Architecture

> Solid arrows show API or data flows. Dotted arrows show scheduling and notification relationships. Arrows do not imply parallel execution.

```mermaid
%%{init: {
	"theme": "base",
	"themeVariables": {
		"background": "#FFFFFF",
		"textColor": "#24313A",
		"lineColor": "#5D6872",
		"edgeLabelBackground": "#FFFFFF"
	},
	"themeCSS": ".edgeLabel p { background-color: #FFFFFF !important; border: 1px solid #30363D !important; border-radius: 3px !important; padding: 2px 5px !important; color: #24313A !important; }"
}}%%

flowchart LR
	subgraph EXT["External Data Provider"]
		direction TB
		CAP["CAP HPI Data Service<br/>via Ford DataPower"]
	end

	subgraph AIR["Astronomer Airflow"]
		direction TB
		REF["Schedule Refresh DAG"]
		ING["Monthly Ingestion DAG"]

		REF -.->|"Updates run dates"| ING
	end

	subgraph GCP["GCP Data Platform"]
		direction TB
		GCS[("Cloud Storage<br/>Validated CSV Files")]
		BQ[("BigQuery<br/>Staging + Main Tables")]

		GCS -->|"Loads and publishes data"| BQ
	end

	EMAIL["Email Notifications<br/>via PSER Relay"]

	CAP <-->|"HTTPS/SOAP"| REF
	CAP <-->|"HTTPS/SOAP"| ING
	ING -->|"Lands validated data"| GCS
	REF -.->|"Reports final refresh outcome"| EMAIL
	ING -.->|"Reports final ingestion outcome"| EMAIL

	classDef external fill:#FFF4DC,stroke:#A86400,color:#3D2A00,stroke-width:2px
	classDef workflow fill:#E8F1FA,stroke:#205A8A,color:#12344D,stroke-width:2px
	classDef storage fill:#E5F5EF,stroke:#167052,color:#103F32,stroke-width:2px
	classDef notification fill:#F0F6E8,stroke:#557A2A,color:#263B13,stroke-width:2px

	class CAP external
	class REF,ING workflow
	class GCS,BQ storage
	class EMAIL notification

	style EXT fill:#FFF8EC,stroke:#C98A2E,color:#6B4300,stroke-width:1.5px
	style AIR fill:#F1F7FC,stroke:#4D82AC,color:#12344D,stroke-width:1.5px
	style GCP fill:#EFF9F5,stroke:#439078,color:#103F32,stroke-width:1.5px

	linkStyle default stroke:#5D6872,stroke-width:1.5px
```