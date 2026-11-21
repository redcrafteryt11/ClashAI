ELEMENTS = ("Hydron", "Helion", "Lithra", "Beryx", "Boran", "Karbon", "Nitra", "Oxion", "Fluora", "Neora",
            "Natrix", "Magnis", "Alumen", "Silix", "Phosra", "Sulfra", "Chlora", "Argos", "Kalix", "Calcis",
            "Skandra", "Titanos", "Vanyx", "Chromis", "Mangora", "Ferrox", "Kobaltis", "Nickra", "Cuprion", "Zinora",
            "Gallix", "Germos", "Arsis", "Selena", "Bromix", "Kryon", "Rubyx", "Strontis", "Yttra", "Zirkon",
            "Niobra", "Molyx", "Techna", "Ruthen", "Rhodos", "Pallas", "Argentum", "Cadmis", "Indira", "Stannos")


def model_name(index, small=False):
    base = ELEMENTS[index % len(ELEMENTS)]
    return f"{base} {index + 1}{' Lite' if small else ''}"


def symbol(index):
    taken = set()
    for i in range(index + 1):
        name = ELEMENTS[i % len(ELEMENTS)]
        options = [name[0] + c for c in name[1:].lower()]
        pick = next((o for o in options if o not in taken), name[:2])
        taken.add(pick)
    return pick
