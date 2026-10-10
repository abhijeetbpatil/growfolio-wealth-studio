import type { components } from '@/lib/api/schema'

type S = components['schemas']
type Opts<T extends string> = readonly { value: T; label: string }[]

// Typed against the API enums, so a backend enum change breaks the build instead of the form.
export const OPTIONS = {
  gender: [
    { value: 'female', label: 'Female' },
    { value: 'male', label: 'Male' },
    { value: 'other', label: 'Other' },
  ] satisfies Opts<S['Gender']>,
  marital_status: [
    { value: 'single', label: 'Single' },
    { value: 'married', label: 'Married' },
    { value: 'divorced', label: 'Divorced' },
    { value: 'widowed', label: 'Widowed' },
  ] satisfies Opts<S['MaritalStatus']>,
  employment_type: [
    { value: 'salaried', label: 'Salaried' },
    { value: 'business_owner', label: 'Business owner' },
    { value: 'freelancer', label: 'Freelancer' },
    { value: 'retired', label: 'Retired' },
    { value: 'student', label: 'Student' },
    { value: 'other', label: 'Other' },
  ] satisfies Opts<S['EmploymentType']>,
  employer_type: [
    { value: 'private', label: 'Private company' },
    { value: 'startup', label: 'Startup' },
    { value: 'govt', label: 'Government' },
    { value: 'psu', label: 'Public sector (PSU)' },
  ] satisfies Opts<S['EmployerType']>,
  risk_appetite: [
    { value: 'conservative', label: 'Conservative: protect what I have' },
    { value: 'moderate', label: 'Moderate: steady growth, some ups and downs' },
    { value: 'aggressive', label: 'Aggressive: maximum growth, big swings are fine' },
  ] satisfies Opts<S['RiskAppetite']>,
  investment_style: [
    { value: 'diy', label: 'I pick investments myself' },
    { value: 'guided', label: 'I want suggestions, I decide' },
    { value: 'automatic', label: 'Set it up and run it for me' },
  ] satisfies Opts<S['InvestmentStyle']>,
}
