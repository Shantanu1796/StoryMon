export const users = [
  { id: 1, name: 'Maya', role: 'Parent', initials: 'MP', color: '#ff8f72' },
  { id: 2, name: 'Rohan', role: 'Parent', initials: 'RK', color: '#7bcbb8' },
  { id: 3, name: 'Nani', role: 'Family', initials: 'SN', color: '#ffc85a' },
]

export const themes = [
  { id: 'space', icon: '🪐', title: 'Cosmic Quest', copy: 'Starlit planets & brave explorers', color: '#7767e8' },
  { id: 'forest', icon: '🌿', title: 'Enchanted Forest', copy: 'Talking trees & tiny wonders', color: '#3ea879' },
  { id: 'ocean', icon: '🐋', title: 'Deep Blue', copy: 'Sea kingdoms & bubbly friends', color: '#388bc4' },
  { id: 'castle', icon: '🏰', title: 'Cloud Kingdom', copy: 'Dragons, castles & kind heroes', color: '#e2726c' },
]

export const questions = [
  { id: 'hero', label: 'Who is our little hero?', hint: 'Name, age and a superpower they wish they had', placeholder: 'Aarav, age 7, wishes he could talk to animals' },
  { id: 'people', label: 'Who should join the adventure?', hint: 'A sibling, grandparent, friend—or even a pet', placeholder: 'Nani and our golden retriever, Momo' },
  { id: 'place', label: 'Is there a special place to feature?', hint: 'Home, school, a landmark or a dream destination', placeholder: 'The old mango tree behind Nani’s house' },
  { id: 'object', label: 'Any treasured object we should include?', hint: 'A toy, family heirloom, drawing or favorite snack', placeholder: 'His red paper airplane' },
  { id: 'lesson', label: 'What should the story gently teach?', hint: 'Kindness, courage, curiosity, sharing...', placeholder: 'Being brave does not mean being unafraid' },
  { id: 'mood', label: 'How should the story feel?', hint: 'Silly, cozy, mysterious, adventurous...', placeholder: 'Playful, warm and a tiny bit mysterious' },
  { id: 'ending', label: 'One wish for the final page?', hint: 'A phrase, surprise, dedication or bedtime note', placeholder: 'End with: Adventure always finds us together' },
]

export const stories = [
  { id: 1, title: 'Milo & the Moon Garden', child: 'Milo', theme: 'Cosmic Quest', time: '2 days ago', cover: 'moon', progress: 100 },
  { id: 2, title: 'The Mango Tree Secret', child: 'Aarav', theme: 'Enchanted Forest', time: '1 week ago', cover: 'forest', progress: 100 },
  { id: 3, title: 'Luna Saves the Sea', child: 'Luna', theme: 'Deep Blue', time: 'Draft', cover: 'ocean', progress: 64 },
]

export const plans = [
  { name: 'Free', price: '₹0', note: 'Try the magic', features: ['1 story / month', '8-page storybook', 'Watermarked video'] },
  { name: 'Pro', price: '₹499', note: 'For little storytellers', features: ['4 stories / month', 'HD book & video', 'Family sharing'] },
  { name: 'Ultra', price: '₹899', note: 'Family favorite', popular: true, features: ['10 stories / month', 'Longer 3-min videos', 'Custom voices'] },
  { name: 'Premium', price: '₹1,499', note: 'The whole family archive', features: ['Unlimited stories', '4K video exports', 'Printed book discount'] },
]

export const featureGroups = [
  { name: 'Create', tone: '#7767e8', features: ['Memory-to-story engine', 'Photo character casting', 'Family likeness preservation', 'Age-smart vocabulary', 'One-tap story remix', 'Multi-photo scene fusion', 'Hand-drawn illustration modes', 'Cinematic video director', 'Custom family voiceover', 'Bedtime-length control'] },
  { name: 'Personalize', tone: '#e36f59', features: ['Values & lesson weaving', 'Family lore vault', 'Favorite-place worldbuilding', 'Pet sidekick creator', 'Cultural festival packs', 'Multilingual storytelling', 'Name pronunciation studio', 'Sensory-friendly narratives', 'Choose-your-path endings', 'Birthday time capsules'] },
  { name: 'Connect', tone: '#2f9a76', features: ['Private family circles', 'WhatsApp story drops', 'Instagram story reels', 'Watch-together rooms', 'Grandparent voice notes', 'Gift-a-story links', 'Classroom-safe sharing', 'Collaborative family prompts', 'Reaction memory wall', 'Scheduled bedtime delivery'] },
  { name: 'Preserve', tone: '#3388bb', features: ['Childhood timeline', 'Smart memory tagging', 'Year-in-stories film', 'Print-ready keepsake books', 'Family archive search', 'Original-photo provenance', 'Private cloud vault', 'Story version history', 'Legacy download bundle', 'Milestone auto-collections'] },
  { name: 'Trust & Grow', tone: '#d49422', features: ['Parent approval gates', 'Kid-safe content guard', 'Face privacy controls', 'No-training privacy pledge', 'Screen-free audio mode', 'Creator marketplace', 'Educator story kits', 'Pediatric expert themes', 'Family insight summaries', 'Story impact dashboard'] },
]

export const releaseWaves = [
  { quarter: 'LIVE', label: 'The Story Core', progress: 100, users: '12.4K', features: ['Memory-to-story', 'Photo casting', 'Storybooks', 'Mini-films', 'Family sharing'] },
  { quarter: 'Q1 2027', label: 'Families, Connected', progress: 72, users: '28K', features: ['Family circles', 'Voice notes', 'Watch together', 'WhatsApp drops'] },
  { quarter: 'Q2 2027', label: 'Every Family’s World', progress: 44, users: '65K', features: ['Languages', 'Culture packs', 'Family lore vault', 'Print books'] },
  { quarter: 'Q3 2027', label: 'The Memory Network', progress: 18, users: '140K', features: ['Timeline', 'Year films', 'Creator market', 'Educator kits'] },
]
