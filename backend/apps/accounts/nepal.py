"""Nepal's 7 provinces and 77 districts (used to check delivery addresses)."""

PROVINCES = {
    "Koshi": [
        "Bhojpur", "Dhankuta", "Ilam", "Jhapa", "Khotang", "Morang", "Okhaldhunga", "Panchthar",
        "Sankhuwasabha", "Solukhumbu", "Sunsari", "Taplejung", "Terhathum", "Udayapur",
    ],
    "Madhesh": ["Bara", "Dhanusha", "Mahottari", "Parsa", "Rautahat", "Saptari", "Sarlahi", "Siraha"],
    "Bagmati": [
        "Bhaktapur", "Chitwan", "Dhading", "Dolakha", "Kathmandu", "Kavrepalanchok", "Lalitpur",
        "Makwanpur", "Nuwakot", "Ramechhap", "Rasuwa", "Sindhuli", "Sindhupalchok",
    ],
    "Gandaki": [
        "Baglung", "Gorkha", "Kaski", "Lamjung", "Manang", "Mustang", "Myagdi", "Nawalpur",
        "Parbat", "Syangja", "Tanahun",
    ],
    "Lumbini": [
        "Arghakhanchi", "Banke", "Bardiya", "Dang", "Eastern Rukum", "Gulmi", "Kapilvastu",
        "Palpa", "Parasi", "Pyuthan", "Rolpa", "Rupandehi",
    ],
    "Karnali": ["Dailekh", "Dolpa", "Humla", "Jajarkot", "Jumla", "Kalikot", "Mugu", "Salyan", "Surkhet", "Western Rukum"],
    "Sudurpashchim": ["Achham", "Baitadi", "Bajhang", "Bajura", "Dadeldhura", "Darchula", "Doti", "Kailali", "Kanchanpur"],
}


def address_errors(province, district):
    """Return {field: message} if the province or district is not valid, else {}."""
    if province not in PROVINCES:
        return {"province": "Choose one of Nepal's 7 provinces."}
    if district not in PROVINCES[province]:
        return {"district": f"{district} is not a district of {province} Province."}
    return {}
