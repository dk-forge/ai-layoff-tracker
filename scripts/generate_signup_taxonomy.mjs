/**
 * Generate signup-taxonomy.json for ALT and, when passed as an argument, TIT.
 * Input: Debian/Ubuntu iso-codes ISO 3166 data and Node's English CLDR names.
 * Usage: node scripts/generate_signup_taxonomy.mjs [path/to/TIT/data/signup-taxonomy.json]
 */
import { readFileSync, writeFileSync } from 'node:fs';

const iso = (part) => {
    const key = `3166-${part}`;
    return JSON.parse(readFileSync(`/usr/share/iso-codes/json/iso_${key}.json`))[key];
};
const english = new Intl.DisplayNames(['en'], { type: 'region' });
const alphabetize = (rows) => Object.fromEntries(rows.sort((a, b) => a[1].label.localeCompare(b[1].label, 'en')));
const countries = alphabetize(iso(1).map(({ alpha_2: country }) => [
    country, { country, label: english.of(country), city: '' },
]));
if (Object.keys(countries).length !== 249) throw new Error('Review the ISO country count');
const states = alphabetize(iso(2).filter(({ code, type }) => code.startsWith('US-') &&
    ['State', 'District'].includes(type)).map(({ code, name }) => [
    code, { country: 'US', label: `${name}, United States`, city: '' },
]));
const alt = new URL('../wordpress-plugin/ai-layoff-tracker/data/', import.meta.url);
const coverage = JSON.parse(readFileSync(new URL('../data/signup-coverage.json', import.meta.url)));
// Keep the published city keys and labels so previous choices still resolve.
const cities = Object.fromEntries(Object.entries(coverage.places).filter(([, place]) => place.city));

const taxonomy = {
    places: { ...countries, ...states, ...cities },
    industry: {
        technology: 'Technology',
        healthcare: 'Healthcare',
        finance: 'Finance',
        education: 'Education',
        manufacturing: 'Manufacturing',
        retail: 'Retail',
        energy: 'Energy',
        media: 'Media',
        government: 'Government',
        nonprofit: 'Nonprofit',
        construction: 'Construction',
        transport_logistics: 'Transportation and logistics',
        hospitality: 'Hospitality',
        professional_services: 'Professional services',
        real_estate: 'Real estate',
        telecommunications: 'Telecommunications',
        agriculture: 'Agriculture',
        legal: 'Legal',
        consumer_goods: 'Consumer goods',
        other: 'Other',
    },
    role: {
        engineering: 'Engineering',
        product: 'Product',
        design: 'Design',
        data: 'Data',
        marketing: 'Marketing',
        sales: 'Sales',
        customer_success: 'Customer success',
        operations: 'Operations',
        finance: 'Finance',
        hr_recruiting: 'HR and recruiting',
        legal: 'Legal',
        it: 'IT',
        healthcare: 'Healthcare',
        education: 'Education',
        administrative: 'Administrative',
        executive: 'Executive',
        other: 'Other',
    },
    aliases: {
        industry: {
            financial_services: 'finance', pharma_biotech: 'healthcare', retail_ecommerce: 'retail',
            energy_utilities: 'energy', telecom: 'telecommunications', media_entertainment: 'media',
            public_sector: 'government', hospitality_travel: 'hospitality', food_beverage: 'consumer_goods',
            automotive: 'manufacturing', aerospace_defence: 'manufacturing', real_estate_construction: 'real_estate',
        },
        role: {
            data_ai: 'data', it_infrastructure: 'it', hr_people: 'hr_recruiting',
            customer_support: 'customer_success', supply_chain: 'operations', manufacturing: 'operations',
            legal_compliance: 'legal', research: 'data', clinical_healthcare: 'healthcare',
        },
    },
};

const output = JSON.stringify(taxonomy, null, 2) + '\n';
writeFileSync(new URL('signup-taxonomy.json', alt), output);
if (process.argv[2]) writeFileSync(process.argv[2], output);
