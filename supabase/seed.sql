-- Milestone 4: Seed predictable big-company opening months (idempotent)
insert into public.historical_cycles (
  company,
  typical_open_month,
  domain,
  careers_url,
  notes
)
select v.company, v.typical_open_month, v.domain, v.careers_url, v.notes
from (
  values
    ('Google', 'July', 'SWE / STEP', 'https://www.google.com/about/careers/applications/students/', 'Summer SWE and STEP internships typically open mid-to-late July with rolling OA invites.'),
    ('Goldman Sachs', 'July', 'FinTech / SWE', 'https://www.goldmansachs.com/careers/students/programs-and-internships', 'Engineering and Quantitative Strategist summer analyst applications usually open in July.'),
    ('Atlassian', 'July', 'SWE', 'https://www.atlassian.com/company/careers/students', 'Early-career SWE internship postings commonly go live in late July.'),
    ('DE Shaw', 'July', 'Quant / SWE', 'https://www.deshaw.com/careers/internships', 'Quant and Systems/Tech intern cycles typically open in July–August.'),
    ('Microsoft', 'August', 'SWE / Data Science', 'https://careers.microsoft.com/v2/global/en/university', 'SWE, PM, and Data Science intern roles usually open in early-to-mid August.'),
    ('Amazon', 'August', 'SWE / ML', 'https://www.amazon.jobs/en/teams/internships-for-students', 'SDE Intern applications typically open in August; OAs are sent in batches.'),
    ('Meta', 'August', 'SWE / Production Eng', 'https://www.metacareers.com/students', 'University SWE and Production Engineering internships usually open in August.'),
    ('Apple', 'August', 'SWE / Hardware', 'https://www.apple.com/careers/us/students.html', 'Team-based SWE and Silicon/Hardware internships start opening in August–September.'),
    ('Stripe', 'August', 'FinTech / Backend', 'https://stripe.com/jobs/university', 'University SWE intern roles typically open in mid-August.'),
    ('Databricks', 'August', 'Data / Systems', 'https://www.databricks.com/company/careers/university-recruiting', 'SWE and Data/ML intern postings generally open in August.'),
    ('Jane Street', 'August', 'Quant / SWE', 'https://www.janestreet.com/join-jane-street/internships/', 'Trading and SWE internship applications open in August.'),
    ('Nvidia', 'August', 'ML / Hardware', 'https://www.nvidia.com/en-us/about-nvidia/careers/university-recruiting/', 'Deep Learning, Systems, and ASIC intern roles begin opening in August.'),
    ('Uber', 'September', 'SWE', 'https://www.uber.com/us/en/careers/teams/university/', 'UberSTAR and Summer SWE internships typically open in early September.'),
    ('LinkedIn', 'September', 'SWE / Data', 'https://careers.linkedin.com/students', 'Summer SWE and Systems/Infra internships usually open in September.'),
    ('Snowflake', 'September', 'Cloud / Systems', 'https://careers.snowflake.com/us/en/students', 'Core Engineering and Cloud intern roles typically open in September.'),
    ('Airbnb', 'September', 'Fullstack / SWE', 'https://careers.airbnb.com/university/', 'Summer SWE intern applications usually open in September.'),
    ('Qualcomm', 'September', 'Hardware / Embedded', 'https://www.qualcomm.com/company/careers/students-and-graduates', 'Embedded, Firmware, and VLSI intern roles commonly open in September–October.'),
    ('Adobe', 'October', 'SWE / Research', 'https://www.adobe.com/careers/university.html', 'Product SWE and Research intern postings typically open in October.'),
    ('Oracle', 'October', 'Cloud / SWE', 'https://www.oracle.com/careers/students-graduates/', 'OCI and Database Engineering intern roles generally open in October.'),
    ('Cisco', 'October', 'Networking / SWE', 'https://www.cisco.com/c/en/us/about/careers/we-are-cisco/students-and-new-graduate-programs.html', 'Software and Network Engineering internships usually open in October.')
) as v(company, typical_open_month, domain, careers_url, notes)
where not exists (
  select 1 from public.historical_cycles hc where hc.company = v.company
);
