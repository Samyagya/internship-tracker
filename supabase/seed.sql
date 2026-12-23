-- 5 sample rows for local UI testing (idempotent)

insert into public.internships (
  company,
  role,
  domain,
  location,
  stipend,
  jd_summary,
  apply_url,
  source_repo,
  verification_status,
  status
)
values
  (
    'Google',
    'Software Engineering Intern, Summer 2027',
    'SWE',
    'Bengaluru, India',
    'INR 1,20,000/month',
    'Work on distributed backend systems, APIs, and production reliability with a mentorship team.',
    'https://careers.google.com/jobs/results/sample-swe-2027',
    'SimplifyJobs/Summer2027-Internships',
    'verified',
    'open'
  ),
  (
    'Microsoft',
    'Data Science Intern',
    'Data Science',
    'Hyderabad, India',
    'INR 1,00,000/month',
    'Build ML evaluation pipelines and run product experimentation on Azure datasets.',
    'https://jobs.careers.microsoft.com/global/en/job/sample-ds-2027',
    'VikashPR/Global-Internship-List',
    'verified',
    'open'
  ),
  (
    'Stripe',
    'Backend Engineering Intern',
    'FinTech',
    'Remote',
    'USD 7,500/month',
    'Develop resilient payment APIs and developer tooling for global merchants.',
    'https://stripe.com/jobs/listing/sample-backend-intern-2027',
    'SimplifyJobs/Summer2027-Internships',
    'verified',
    'open'
  ),
  (
    'Notion',
    'Product Engineering Intern',
    'Fullstack',
    'San Francisco, CA',
    'USD 8,000/month',
    'Ship collaborative editor features across TypeScript, React, and Node services.',
    'https://boards.greenhouse.io/notion/jobs/sample-product-intern-2027',
    'SimplifyJobs/Summer2027-Internships',
    'not_verified',
    'open'
  ),
  (
    'Razorpay',
    'Frontend Engineering Intern',
    'Frontend',
    'Bengaluru, India',
    'INR 50,000/month',
    'Build merchant dashboard flows and accessible UI components in Next.js and Tailwind.',
    'https://razorpay.com/jobs/sample-frontend-intern-2027',
    'VikashPR/Global-Internship-List',
    'not_verified',
    'open'
  )
on conflict (apply_url) do nothing;
