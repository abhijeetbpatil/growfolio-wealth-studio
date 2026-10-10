const dateFmt = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'long', year: 'numeric' })
export const publishedOn = (iso: string | null) => (iso ? dateFmt.format(new Date(iso)) : 'Draft')
