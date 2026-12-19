# Projects Master

One place for all 23 portfolio projects, each in its own folder. Every folder holds a copy of that project's code from its own repository (the `main` branch as of 2026-12-19). The commit history stays in the separate repositories.

Each folder has its own README with what it does, how to run it, and how to run its tests.

## Data engineering

| Project | Folder | Own repo |
|---|---|---|
| Data Warehouse Migration & Star Schema Redesign | [data-warehouse-migration-and-star-schema-redesign](data-warehouse-migration-and-star-schema-redesign/) | [repo](https://github.com/vinaypant33/data-warehouse-migration-and-star-schema-redesign) |
| End to End ELT Pipeline (Airflow + dbt) | [end-to-end-elt-pipeline-airflow-dbt](end-to-end-elt-pipeline-airflow-dbt/) | [repo](https://github.com/vinaypant33/end-to-end-elt-pipeline-airflow-dbt) |
| Real Time Streaming Analytics Pipeline | [real-time-streaming-analytics-pipeline](real-time-streaming-analytics-pipeline/) | [repo](https://github.com/vinaypant33/real-time-streaming-analytics-pipeline) |
| Data Engineering Pipeline: ETL, Validation & Warehouse Reporting | [data-engineering-pipeline-etl-validation-and-warehouse-reporting](data-engineering-pipeline-etl-validation-and-warehouse-reporting/) | [repo](https://github.com/vinaypant33/data-engineering-pipeline-etl-validation-and-warehouse-reporting) |

## Machine learning and deep learning

| Project | Folder | Own repo |
|---|---|---|
| Time Series Anomaly Detection for IoT Sensor Data | [time-series-anomaly-detection-for-iot-sensor-data](time-series-anomaly-detection-for-iot-sensor-data/) | [repo](https://github.com/vinaypant33/time-series-anomaly-detection-for-iot-sensor-data) |
| Support Ticket Sentiment Classifier (NLP) | [support-ticket-sentiment-classifier-nlp](support-ticket-sentiment-classifier-nlp/) | [repo](https://github.com/vinaypant33/support-ticket-sentiment-classifier-nlp) |
| Product Defect Detection from Images (Deep Learning) | [product-defect-detection-from-images-deep-learning](product-defect-detection-from-images-deep-learning/) | [repo](https://github.com/vinaypant33/product-defect-detection-from-images-deep-learning) |
| Image Classification & Feature Extraction with Deep Learning | [image-classification-and-feature-extraction-with-deep-learning](image-classification-and-feature-extraction-with-deep-learning/) | [repo](https://github.com/vinaypant33/image-classification-and-feature-extraction-with-deep-learning) |
| Retail Demand & Price Elasticity Forecasting Model | [retail-demand-and-price-elasticity-forecasting-model](retail-demand-and-price-elasticity-forecasting-model/) | [repo](https://github.com/vinaypant33/retail-demand-and-price-elasticity-forecasting-model) |
| Loan Default / Credit Risk Scoring Model | [loan-default-credit-risk-scoring-model](loan-default-credit-risk-scoring-model/) | [repo](https://github.com/vinaypant33/loan-default-credit-risk-scoring-model) |
| Demand Forecasting ML Pipeline for Operations | [demand-forecasting-ml-pipeline-for-operations](demand-forecasting-ml-pipeline-for-operations/) | [repo](https://github.com/vinaypant33/demand-forecasting-ml-pipeline-for-operations) |
| AI-Powered Room Pricing & Revenue Optimization System | [ai-powered-room-pricing-and-revenue-optimization-system](ai-powered-room-pricing-and-revenue-optimization-system/) | [repo](https://github.com/vinaypant33/ai-powered-room-pricing-and-revenue-optimization-system) |

## Analytics and dashboards

| Project | Folder | Own repo |
|---|---|---|
| Customer Churn Analysis & Retention Insights | [customer-churn-analysis-and-retention-insights](customer-churn-analysis-and-retention-insights/) | [repo](https://github.com/vinaypant33/customer-churn-analysis-and-retention-insights) |
| Sales KPI Dashboard & Cohort Analysis System | [sales-kpi-dashboard-and-cohort-analysis-system](sales-kpi-dashboard-and-cohort-analysis-system/) | [repo](https://github.com/vinaypant33/sales-kpi-dashboard-and-cohort-analysis-system) |
| Warehouse Demand Forecasting & Operations Analytics Dashboard | [warehouse-demand-forecasting-and-operations-analytics-dashboard](warehouse-demand-forecasting-and-operations-analytics-dashboard/) | [repo](https://github.com/vinaypant33/warehouse-demand-forecasting-and-operations-analytics-dashboard) |

## Web apps and APIs

| Project | Folder | Own repo |
|---|---|---|
| Client Portal Web App (React + Flask) | [client-portal-web-app-react-flask](client-portal-web-app-react-flask/) | [repo](https://github.com/vinaypant33/client-portal-web-app-react-flask) |
| Full-Stack Operations Dashboard (React + Django) | [full-stack-operations-dashboard-react-django](full-stack-operations-dashboard-react-django/) | [repo](https://github.com/vinaypant33/full-stack-operations-dashboard-react-django) |
| Inventory Management REST API Platform | [inventory-management-rest-api-platform](inventory-management-rest-api-platform/) | [repo](https://github.com/vinaypant33/inventory-management-rest-api-platform) |

## Desktop and mobile apps

| Project | Folder | Own repo |
|---|---|---|
| Employee Attendance & Payroll Manager (C#/WPF) | [employee-attendance-and-payroll-manager-csharp-wpf](employee-attendance-and-payroll-manager-csharp-wpf/) | [repo](https://github.com/vinaypant33/employee-attendance-and-payroll-manager-csharp-wpf) |
| Inventory & POS Desktop Application (C#/WPF) | [inventory-and-pos-desktop-application-csharp-wpf](inventory-and-pos-desktop-application-csharp-wpf/) | [repo](https://github.com/vinaypant33/inventory-and-pos-desktop-application-csharp-wpf) |
| Task Automation Utility Suite (C# + Python) | [task-automation-utility-suite-csharp-python](task-automation-utility-suite-csharp-python/) | [repo](https://github.com/vinaypant33/task-automation-utility-suite-csharp-python) |
| Field Service & Delivery Tracking App (Android) | [field-service-and-delivery-tracking-app-android](field-service-and-delivery-tracking-app-android/) | [repo](https://github.com/vinaypant33/field-service-and-delivery-tracking-app-android) |
| Personal Finance / Expense Tracker App (Android) | [personal-finance-expense-tracker-app-android](personal-finance-expense-tracker-app-android/) | [repo](https://github.com/vinaypant33/personal-finance-expense-tracker-app-android) |

## Notes

- The CI workflows inside each folder (`<project>/.github/workflows`) only run in that project's own repository, not here.
- Some parts were written but never run: the Android app screens, the React frontends, and the adapters for Kafka, Airflow, Snowflake and similar services. The core logic of every project has passing tests in its own folder.
