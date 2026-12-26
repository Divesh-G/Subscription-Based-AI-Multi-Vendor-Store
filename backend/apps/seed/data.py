"""Building blocks for the demo data. Shop and people names are invented; product brands are
real brands a Nepali shop would sell. Prices are typical Nepali rupee prices, rounded."""

# ---------- people ----------
FIRST = ["Aarati", "Aayush", "Anil", "Anita", "Bibek", "Bikash", "Bimala", "Binod", "Deepa", "Dipendra",
         "Gita", "Hari", "Ishwor", "Januka", "Kabita", "Kamal", "Kiran", "Kripa", "Laxmi", "Manish",
         "Manisha", "Nabin", "Nirmala", "Nisha", "Pemba", "Pooja", "Prakash", "Pratima", "Rabin", "Rajesh",
         "Ramesh", "Rekha", "Rojina", "Sabina", "Sagar", "Samjhana", "Sandeep", "Sanjay", "Sarita", "Shristi",
         "Sita", "Sudip", "Suman", "Sunita", "Suraj", "Sushma", "Tashi", "Umesh", "Usha", "Yamuna"]
LAST = ["Adhikari", "Bhandari", "Bhattarai", "Chaudhary", "Dahal", "Gurung", "Karki", "Khadka", "KC", "Lama",
        "Magar", "Maharjan", "Neupane", "Pandey", "Poudel", "Rai", "Regmi", "Sapkota", "Shakya", "Sharma",
        "Shrestha", "Subedi", "Tamang", "Thapa", "Yadav"]
PLACES = [("Bagmati", "Kathmandu", "Kathmandu Metropolitan City"), ("Bagmati", "Lalitpur", "Lalitpur Metropolitan City"),
          ("Bagmati", "Bhaktapur", "Bhaktapur Municipality"), ("Gandaki", "Kaski", "Pokhara Metropolitan City"),
          ("Koshi", "Sunsari", "Dharan Sub-Metropolitan City"), ("Lumbini", "Rupandehi", "Butwal Sub-Metropolitan City"),
          ("Koshi", "Morang", "Biratnagar Metropolitan City"), ("Bagmati", "Chitwan", "Bharatpur Metropolitan City"),
          ("Madhesh", "Dhanusha", "Janakpur Sub-Metropolitan City"), ("Sudurpashchim", "Kailali", "Dhangadhi Sub-Metropolitan City")]

# ---------- shops: (category slug or leaf name, how many, name endings) ----------
TOWNS = ["Asan", "Bagbazar", "Lazimpat", "Patan", "Thimi", "Lakeside", "Dharan", "Butwal", "Itahari", "Narayangadh",
         "Kirtipur", "Baneshwor", "Thamel", "Boudha", "Jawalakhel", "Kalanki", "Chabahil", "Koteshwor", "Bhairahawa",
         "Hetauda", "Nepalgunj", "Birtamod", "Damak", "Tansen", "Banepa", "Dhulikhel", "Gorkha", "Ilam", "Bandipur",
         "Palpa", "Sauraha", "Tokha", "Godawari", "Budhanilkantha", "Sankhu", "Panauti", "Bardibas", "Lahan", "Beni", "Besisahar"]
SHOP_KINDS = [
    ("electronics", 12, ["Mobile Hub", "Digital", "Tech Point", "Gadget Ghar", "Electronics", "Smart Store"]),
    ("fashion", 9, ["Fashion House", "Kapada Pasal", "Style Corner", "Boutique", "Footwear", "Wears"]),
    ("home", 5, ["Bhada Pasal", "Home Store", "Kitchen Corner"]),
    ("groceries", 4, ["Tea House", "Kirana", "Organic Store"]),
    ("beauty", 3, ["Beauty Corner", "Cosmetics"]),
    ("sports", 3, ["Sports", "Outdoor Gear"]),
    ("accessories", 4, ["Accessories", "Bags and More"]),
]
# Quality of a shop decides its ratings, delivery and cancellations (and so its Trust Score).
# (share of shops, rating offset, on-time probability, vendor-cancel probability, median reply minutes)
QUALITY = {
    "excellent": (0.25, 0.5, 0.97, 0.01, 12),
    "good": (0.40, 0.2, 0.90, 0.03, 35),
    "average": (0.25, -0.2, 0.78, 0.07, 90),
    "poor": (0.10, -0.9, 0.55, 0.16, 240),
}

# ---------- catalog ----------
# Phones: brand, model, battery, camera, [(ram, storage, price)]
PHONES = [
    ("Samsung", "Galaxy A15", 5000, 50, [(6, 128, 22999), (8, 128, 25999)]),
    ("Samsung", "Galaxy A25", 5000, 50, [(8, 128, 31999), (8, 256, 35999)]),
    ("Samsung", "Galaxy A35", 5000, 50, [(8, 128, 42999)]),
    ("Samsung", "Galaxy A55", 5000, 50, [(8, 256, 56999)]),
    ("Samsung", "Galaxy M14", 6000, 50, [(4, 128, 19999)]),
    ("Samsung", "Galaxy S24", 4000, 50, [(8, 256, 129999)]),
    ("Samsung", "Galaxy S23 FE", 4500, 50, [(8, 256, 79999)]),
    ("Xiaomi", "Redmi 13C", 5000, 50, [(4, 128, 15999), (6, 128, 17999)]),
    ("Xiaomi", "Redmi Note 13", 5000, 108, [(8, 128, 29999), (8, 256, 32999)]),
    ("Xiaomi", "Redmi Note 13 Pro", 5100, 200, [(8, 256, 42999)]),
    ("Xiaomi", "Poco X6 Pro", 5000, 64, [(12, 256, 47999)]),
    ("Realme", "C55", 5000, 64, [(6, 128, 20999)]),
    ("Realme", "12 Pro", 5000, 50, [(8, 256, 44999)]),
    ("Vivo", "Y28", 6000, 50, [(8, 128, 26999)]),
    ("Vivo", "V30", 5000, 50, [(12, 256, 62999)]),
    ("Oppo", "A79", 5000, 50, [(8, 128, 31999)]),
    ("Oppo", "Reno 11", 4800, 50, [(8, 256, 59999)]),
    ("Apple", "iPhone 13", 3240, 12, [(4, 128, 104999)]),
    ("Apple", "iPhone 15", 3349, 48, [(6, 128, 139999)]),
    ("OnePlus", "Nord CE4", 5500, 50, [(8, 128, 39999)]),
    ("Honor", "X7b", 6000, 108, [(8, 128, 25999)]),
    ("Infinix", "Hot 40", 5000, 50, [(8, 128, 19999)]),
    ("Tecno", "Spark 20", 5000, 50, [(8, 128, 18499)]),
    ("Nokia", "G42", 5000, 50, [(6, 128, 21999)]),
    ("Motorola", "G54", 6000, 50, [(8, 128, 27999)]),
]
PHONE_TITLES = [
    "{brand} {model}, {ram} GB RAM, {storage} GB",
    "{brand} {model} ({ram}GB/{storage}GB)",
    "{brand} {model} {storage}GB, {ram}GB RAM, official warranty",
    "New {brand} {model} {ram}/{storage} GB",
    "{brand} {model} {ram}GB RAM {storage}GB storage",
]
# Laptops: brand, model, processor, ram, storage, screen, price
LAPTOPS = [
    ("Lenovo", "IdeaPad Slim 3", "Intel Core i5", 8, 512, 15.6, 79999), ("Lenovo", "ThinkPad E14", "Intel Core i7", 16, 512, 14, 124999),
    ("Lenovo", "LOQ 15", "Intel Core i5", 16, 512, 15.6, 129999), ("HP", "Pavilion 15", "Intel Core i5", 16, 512, 15.6, 94999),
    ("HP", "Victus 15", "AMD Ryzen 5", 16, 512, 15.6, 109999), ("HP", "250 G9", "Intel Core i3", 8, 256, 15.6, 59999),
    ("Dell", "Inspiron 3520", "Intel Core i5", 8, 512, 15.6, 82999), ("Dell", "Vostro 3430", "Intel Core i3", 8, 512, 14, 67999),
    ("Asus", "VivoBook 15", "Intel Core i3", 8, 512, 15.6, 62999), ("Asus", "TUF Gaming F15", "Intel Core i5", 16, 512, 15.6, 119999),
    ("Acer", "Aspire 7", "AMD Ryzen 5", 16, 512, 15.6, 99999), ("Acer", "Nitro V 15", "Intel Core i5", 16, 512, 15.6, 114999),
    ("Apple", "MacBook Air M2", "Apple M2", 8, 256, 13.6, 164999), ("Apple", "MacBook Air M3", "Apple M3", 16, 512, 15.3, 239999),
    ("MSI", "Modern 14", "Intel Core i5", 8, 512, 14, 84999),
]
LAPTOP_TITLES = ["{brand} {model} laptop, {processor}, {ram}GB RAM, {storage}GB SSD",
                 "{brand} {model} ({processor}, {ram}/{storage} GB) {screen} inch",
                 "{brand} {model} notebook {ram}GB {storage}GB SSD"]
# Audio: brand, model, kind, battery hours, price
AUDIO = [
    ("JBL", "Tune 520BT", "wireless headphones", 57, 7999), ("JBL", "Go 3", "portable bluetooth speaker", 5, 4999),
    ("JBL", "Flip 6", "portable bluetooth speaker", 12, 15999), ("JBL", "Wave Buds", "true wireless earbuds", 32, 5999),
    ("Sony", "WH-CH520", "wireless headphones", 50, 8499), ("Sony", "WH-1000XM5", "noise cancelling headphones", 30, 54999),
    ("Sony", "WF-C700N", "true wireless earbuds", 20, 14999), ("boAt", "Airdopes 141", "true wireless earbuds", 42, 2499),
    ("boAt", "Rockerz 450", "wireless headphones", 15, 2999), ("boAt", "Stone 350", "portable bluetooth speaker", 12, 2799),
    ("Xiaomi", "Redmi Buds 5", "true wireless earbuds", 40, 4499), ("Samsung", "Galaxy Buds FE", "true wireless earbuds", 21, 11999),
    ("Apple", "AirPods 3", "true wireless earbuds", 30, 32999), ("Realme", "Buds T300", "true wireless earbuds", 40, 4299),
    ("Marshall", "Emberton II", "portable bluetooth speaker", 30, 28999), ("Anker", "Soundcore Life Q30", "noise cancelling headphones", 40, 11999),
    ("Edifier", "R1280T", "bookshelf speakers", 0, 17999), ("Boult", "Z40", "true wireless earbuds", 60, 2299),
    ("Sony", "SRS-XB100", "portable bluetooth speaker", 16, 7499), ("JBL", "Tune 760NC", "noise cancelling headphones", 35, 13999),
]

# Single-seller categories: (noun, materials, audience words, low price, high price)
CLOTHING = [
    ("kurta", ["cotton", "linen", "silk", "rayon"], ["for women"], 1200, 3800),
    ("saree", ["silk", "cotton", "georgette", "chiffon"], [""], 2500, 12000),
    ("dhaka topi", ["dhaka cloth"], ["for men"], 450, 1200),
    ("daura suruwal set", ["cotton", "khadi"], ["for men"], 3500, 8000),
    ("pashmina shawl", ["pashmina", "cashmere wool"], ["for women", ""], 3500, 14000),
    ("woollen sweater", ["wool", "acrylic wool"], ["for men", "for women", "for kids"], 1500, 4500),
    ("denim jeans", ["denim", "stretch denim"], ["for men", "for women"], 1800, 4200),
    ("round neck t-shirt", ["cotton", "polyester"], ["for men", "for women", "for kids"], 600, 1600),
    ("hoodie", ["fleece", "cotton fleece"], ["for men", "for women"], 1800, 4000),
    ("down jacket", ["polyester", "nylon"], ["for men", "for women"], 4500, 12000),
    ("formal shirt", ["cotton", "linen"], ["for men"], 1400, 3500),
    ("kurta suruwal set", ["cotton", "rayon", "silk"], ["for women", "for girls"], 2200, 6500),
    ("cotton pyjama set", ["cotton"], ["for women", "for men", "for kids"], 900, 2200),
    ("leggings", ["cotton lycra"], ["for women", "for girls"], 450, 1100),
    ("track pants", ["polyester", "cotton"], ["for men", "for women"], 1100, 2600),
]
CLOTHING_WORDS = ["Handwoven", "Classic", "Slim fit", "Printed", "Plain", "Embroidered", "Everyday", "Festive", "Regular fit", "Soft"]
SHOES = [
    ("running shoes", ["mesh", "knit"], ["Goldstar", "Shikhar", "Caliber", "Adidas", "Puma"], 1800, 9500),
    ("sneakers", ["canvas", "leather", "suede"], ["Goldstar", "Converse", "Puma", "Caliber"], 1600, 8500),
    ("formal shoes", ["leather"], ["Bata", "Red Chief", "Caliber"], 2800, 7500),
    ("sandals", ["leather", "rubber"], ["Bata", "Paragon", "Goldstar"], 700, 2800),
    ("hiking boots", ["leather", "suede"], ["Caliber", "Shikhar", "Quechua"], 4500, 14000),
    ("slippers", ["rubber", "EVA"], ["Paragon", "Bata"], 300, 900),
    ("school shoes", ["leather", "synthetic leather"], ["Bata", "Goldstar"], 1100, 2600),
    ("football boots", ["synthetic", "leather"], ["Nivia", "Adidas", "Puma"], 2200, 9500),
    ("loafers", ["suede", "leather"], ["Red Chief", "Bata"], 2200, 5500),
    ("trekking shoes", ["mesh", "leather"], ["Shikhar", "Caliber", "Quechua"], 3500, 9000),
]
KITCHEN = [
    ("pressure cooker", ["aluminium", "stainless steel"], [3000, 5000], 2500, 6500),
    ("kadai", ["iron", "stainless steel", "non-stick aluminium"], [0], 900, 3500),
    ("copper water jug", ["copper"], [1500, 2000], 1800, 4500),
    ("steel water bottle", ["stainless steel"], [750, 1000], 500, 1800),
    ("tiffin box", ["stainless steel"], [0], 600, 2200),
    ("non-stick frying pan", ["non-stick aluminium"], [0], 1200, 3800),
    ("brass karuwa", ["brass"], [1000], 2500, 6000),
    ("dinner set", ["ceramic", "melamine", "stainless steel"], [0], 3500, 12000),
    ("thermos flask", ["stainless steel"], [500, 1000], 900, 2800),
    ("masala box", ["stainless steel"], [0], 700, 1800),
    ("electric kettle", ["stainless steel"], [1500, 1800], 1800, 4500),
    ("rice cooker", ["aluminium"], [1800, 2800], 3200, 7500),
]
KITCHEN_WORDS = ["Heavy", "Classic", "Premium", "Everyday", "Handmade", "Traditional", "Easy-clean"]
TEA = [
    ("green tea", [100, 250], 350, 1200), ("orthodox black tea", [100, 250, 500], 450, 1800),
    ("CTC tea", [500, 1000], 350, 900), ("arabica coffee beans", [250, 500], 900, 2600),
    ("ground coffee", [250], 800, 1800), ("masala tea", [200], 350, 750),
    ("tulsi herbal tea", [100], 300, 650), ("first flush tea", [100], 900, 2400),
    ("instant coffee", [100, 200], 450, 1200), ("lemongrass tea", [100], 300, 650),
]
TEA_BRANDS = ["Mai Valley Leaf", "Sandakpur Gardens", "Antu Hills", "Gulmi Beans", "Nuwakot Roast", "Kanyam Estate"]
TEA_PLACES = ["Ilam", "Dhankuta", "Gulmi", "Nuwakot", "Panchthar", "Kaski"]
BEAUTY = [("herbal shampoo", ["Himalaya", "Dabur", "Patanjali"], 350, 900), ("face wash", ["Himalaya", "Garnier", "Cetaphil"], 300, 1600),
          ("sunscreen SPF 50", ["Neutrogena", "Lakme", "Minimalist"], 700, 2200), ("lip balm", ["Nivea", "Himalaya"], 150, 450),
          ("aloe vera gel", ["Patanjali", "Nature Republic"], 250, 900), ("hair oil", ["Parachute", "Dabur", "Bajaj"], 200, 650),
          ("moisturising cream", ["Nivea", "Ponds", "Cetaphil"], 350, 1800), ("kajal", ["Lakme", "Maybelline"], 250, 600),
          ("body lotion", ["Vaseline", "Nivea"], 400, 950), ("perfume", ["Fogg", "Wild Stone", "Engage"], 600, 2500)]
SPORTS = [("football", ["Nivia", "Adidas", "Vector X"], 900, 3500), ("cricket bat", ["SG", "SS", "Kookaburra"], 2500, 12000),
          ("yoga mat", ["Decathlon", "Boldfit"], 900, 2800), ("badminton racket", ["Yonex", "Li-Ning"], 1500, 7500),
          ("dumbbell set", ["Kore", "Boldfit"], 1800, 6500), ("skipping rope", ["Boldfit", "Nivia"], 250, 900),
          ("trekking pole", ["Quechua", "Shikhar"], 1200, 3800), ("cycling helmet", ["Btwin", "Giant"], 2200, 6500),
          ("table tennis bat", ["Stag", "Butterfly"], 900, 4500), ("basketball", ["Spalding", "Nivia"], 1500, 4500)]
ACCESSORIES = [("leather wallet", ["Woodland", "Local leather"], 800, 3500), ("laptop backpack", ["Wildcraft", "American Tourister", "Skybags"], 2200, 7500),
               ("sunglasses", ["Fastrack", "Ray-Ban"], 1200, 18000), ("wrist watch", ["Casio", "Titan", "Fastrack"], 2500, 15000),
               ("leather belt", ["Woodland", "Local leather"], 600, 2500), ("phone cover", ["Spigen", "Generic"], 300, 1800),
               ("power bank 20000 mAh", ["Xiaomi", "Anker", "Ambrane"], 2500, 6500), ("USB-C charging cable", ["Anker", "Baseus"], 400, 1500),
               ("laptop sleeve", ["Generic", "Tomtoc"], 900, 2800), ("umbrella", ["Generic", "Sun Brand"], 450, 1500)]

DESCRIPTIONS = {
    "Mobile phones": "Brand-new smartphone with official warranty. Dual SIM, fast charging, box with charger and cable.",
    "Laptops": "Laptop with charger and one year warranty. Windows activated, good for study, office and light editing.",
    "Audio": "Clear sound with deep bass. Bluetooth pairing, charging cable in the box, six months warranty.",
    "Clothing": "Comfortable fabric, true to size. Gentle wash, do not bleach. Made for everyday and festive wear.",
    "Shoes": "Comfortable sole with good grip. True to size; choose one size up for thick socks.",
    "Kitchen": "Strong and easy to clean, made for daily cooking in a Nepali kitchen.",
    "Tea and coffee": "Fresh from the hills, packed in an airtight pouch. Store in a cool, dry place.",
    "beauty": "Gentle on skin, suitable for daily use. Check the ingredients if you have allergies.",
    "sports": "Made for practice and play, light and durable. Good for beginners and regular players.",
    "accessories": "Everyday accessory, well finished and durable. Makes a good gift.",
}
# Which categories customers who like one also look at (gives the recommender co-visits).
COMPLEMENTS = {
    "Mobile phones": ["Audio", "accessories"], "Laptops": ["accessories", "Audio"], "Audio": ["Mobile phones"],
    "Clothing": ["Shoes", "accessories"], "Shoes": ["Clothing", "sports"], "Kitchen": ["Tea and coffee"],
    "Tea and coffee": ["Kitchen"], "beauty": ["Clothing"], "sports": ["Shoes"], "accessories": ["Mobile phones", "Clothing"],
}
REVIEWS = {
    5: ["Excellent, exactly as described.", "Ramro cha, fast delivery!", "Very happy with this, will buy again.", "Original product, well packed."],
    4: ["Good product for the price.", "Thik cha, delivery was a day late.", "Works well, packaging could be better.", "Good quality overall."],
    3: ["Okay, not as good as expected.", "Average. Does the job.", "Colour was a bit different from the photo."],
    2: ["Not happy, quality is poor.", "Late delivery and the box was damaged."],
    1: ["Very bad, not as described.", "Stopped working after a week."],
}
