"""Sample profiles added to a new database, so Discover isn't empty.

Sample profiles can't sign in. The ones with likes_back=True like anyone
who likes them, so you can try out matching and messages on your own.
"""

SAMPLE_PROFILES = [
    {"name": "Maya", "age": 27, "city": "Chicago, IL", "job": "Pediatric nurse",
     "bio": "Weekend hiker, weekday coffee snob. Looking for someone to split dumplings with.",
     "interests": ["Hiking", "Coffee", "Board games"], "colors": ["#e8748f", "#f47c6e"], "likes_back": True},
    {"name": "Jordan", "age": 29, "city": "Austin, TX", "job": "Product designer",
     "bio": "I will absolutely judge your playlist, but kindly. Live music any night of the week.",
     "interests": ["Live music", "Design", "Tacos"], "colors": ["#7db8ec", "#1e7a8c"], "likes_back": True},
    {"name": "Priya", "age": 26, "city": "Seattle, WA", "job": "Software engineer",
     "bio": "Rainy-day reader and sunny-day kayaker. Tell me your favorite book and why.",
     "interests": ["Reading", "Kayaking", "Cooking"], "colors": ["#f47c6e", "#e8748f"], "likes_back": False},
    {"name": "Sam", "age": 31, "city": "Denver, CO", "job": "High school teacher",
     "bio": "Teaching history by day, losing at trivia by night. Dog person, cat tolerant.",
     "interests": ["Trivia", "Dogs", "Skiing"], "colors": ["#1e7a8c", "#7db8ec"], "likes_back": True},
    {"name": "Elena", "age": 28, "city": "Miami, FL", "job": "Architect",
     "bio": "Sketchbook always in my bag. Beach sunsets and long walks through old neighborhoods.",
     "interests": ["Architecture", "Beach", "Salsa"], "colors": ["#e8748f", "#7db8ec"], "likes_back": False},
    {"name": "Chris", "age": 30, "city": "New York, NY", "job": "Chef",
     "bio": "I'll cook, you pick the movie. Fair trade? Always hunting for the best bagel.",
     "interests": ["Cooking", "Film", "Running"], "colors": ["#f47c6e", "#1e7a8c"], "likes_back": True},
    {"name": "Ava", "age": 25, "city": "Los Angeles, CA", "job": "Photographer",
     "bio": "Golden hour enthusiast. Will make you stop the car for a good view.",
     "interests": ["Photography", "Road trips", "Yoga"], "colors": ["#7db8ec", "#e8748f"], "likes_back": False},
    {"name": "Noah", "age": 32, "city": "Portland, OR", "job": "Physical therapist",
     "bio": "Trail runner, amateur baker, and the friend who always brings snacks.",
     "interests": ["Running", "Baking", "Camping"], "colors": ["#1e7a8c", "#f47c6e"], "likes_back": True},
]
