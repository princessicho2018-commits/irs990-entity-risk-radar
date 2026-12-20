# IRS 990 & Entity Fraud Risk Triage Report (DEMO mode)

Entities evaluated: **7** | Shared-address clusters: **1** | Cross-entity officer links: **1**

| EIN | Organization | Score | Tier | Program % | Officer Comp % | Benford MAD | Primary Red Flags |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| 88-9000101 | Meridian Civic Impact Initiative | 100 | HIGH | 12.0% | 51.4% | 0.17915 | Shell/pass-through profile: $2,450,000 revenue, 0 employees, 12.0% program ratio; Extreme YoY revenue spike (+1261%); Officer compensation outlier (51.5% of expenses, z=1.28); Shared physical address across multiple EINs; Overlapping officer across multiple EINs; Benford 1st-digit nonconformity (MAD=0.17915, chi2=1163.64) |
| 88-9000102 | Harbor Global Relief Foundation | 80 | HIGH | 32.0% | 47.7% | 0.01092 | Low program expense ratio (32.0%); Extreme YoY revenue spike (+326%); Officer compensation outlier (47.7% of expenses, z=1.09); Shared physical address across multiple EINs; Overlapping officer across multiple EINs |
| 75-1000007 | Red River Workforce Partners | 40 | MEDIUM | 51.4% | 47.1% | 0.17915 | Officer compensation outlier (47.1% of expenses, z=1.07); Benford 1st-digit nonconformity (MAD=0.17915, chi2=1225.95) |
| 75-1000001 | North Texas Literacy Alliance | 20 | LOW | 84.9% | 7.3% | 0.02244 | Benford 1st-digit nonconformity (MAD=0.02244, chi2=17.58) |
| 75-1000002 | Metroplex Youth STEM Fund | 0 | LOW | 82.0% | 11.0% | 0.01431 | None |
| 75-1000003 | Gulf Coast Community Health Net | 0 | LOW | 84.1% | 5.9% | 0.01001 | None |
| 75-1000004 | Prairie Heritage Preservation | 0 | LOW | 79.0% | 12.1% | 0.01729 | None |

## Entity-Resolution Link Findings

- **Shared Address (`990 SUITE B HARBOR BLVD, WILMINGTON, DE 19801`):** 88-9000101 (Meridian Civic Impact Initiative); 88-9000102 (Harbor Global Relief Foundation)
- **Shared Officer (`VICTOR STERLING`, Combined Comp $1,850,000):** 88-9000101 (Meridian Civic Impact Initiative); 88-9000102 (Harbor Global Relief Foundation)
