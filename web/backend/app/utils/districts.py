"""Viloyatlar bo'yicha tumanlar va viloyatga bo'ysunuvchi shaharlar.

Sektor B (tumanlar) uchun boshlang'ich ro'yxat. Bazaga bir marta qo'shiladi,
keyin boshqaruv panelidan tahrirlanadi (nomini o'zgartirish, qo'shish,
o'chirish) — shu sababli ma'muriy o'zgarishlarni panel orqali kiritish mumkin.
"""

DISTRICTS: dict[str, list[str]] = {
    # Toshkent shahri
    "01": [
        "Bektemir tumani", "Chilonzor tumani", "Mirobod tumani", "Mirzo Ulugʻbek tumani",
        "Olmazor tumani", "Sergeli tumani", "Shayxontohur tumani", "Uchtepa tumani",
        "Yakkasaroy tumani", "Yangihayot tumani", "Yashnobod tumani", "Yunusobod tumani",
    ],
    # Toshkent viloyati
    "02": [
        "Bekobod tumani", "Boʻka tumani", "Boʻstonliq tumani", "Chinoz tumani",
        "Ohangaron tumani", "Oqqoʻrgʻon tumani", "Oʻrta Chirchiq tumani", "Parkent tumani",
        "Piskent tumani", "Qibray tumani", "Quyi Chirchiq tumani", "Toshkent tumani",
        "Yangiyoʻl tumani", "Yuqori Chirchiq tumani", "Zangiota tumani",
        "Angren shahri", "Bekobod shahri", "Chirchiq shahri", "Nurafshon shahri",
        "Ohangaron shahri", "Olmaliq shahri", "Yangiyoʻl shahri",
    ],
    # Andijon viloyati
    "03": [
        "Andijon tumani", "Asaka tumani", "Baliqchi tumani", "Boʻston tumani",
        "Buloqboshi tumani", "Izboskan tumani", "Jalaquduq tumani", "Marhamat tumani",
        "Oltinkoʻl tumani", "Paxtaobod tumani", "Qoʻrgʻontepa tumani", "Shahrixon tumani",
        "Ulugʻnor tumani", "Xoʻjaobod tumani",
        "Andijon shahri", "Xonobod shahri",
    ],
    # Fargʻona viloyati
    "04": [
        "Bagʻdod tumani", "Beshariq tumani", "Buvayda tumani", "Dangʻara tumani",
        "Fargʻona tumani", "Furqat tumani", "Oltiariq tumani", "Oʻzbekiston tumani",
        "Qoʻshtepa tumani", "Quva tumani", "Rishton tumani", "Soʻx tumani",
        "Toshloq tumani", "Uchkoʻprik tumani", "Yozyovon tumani",
        "Fargʻona shahri", "Margʻilon shahri", "Qoʻqon shahri", "Quvasoy shahri",
    ],
    # Namangan viloyati
    "05": [
        "Chortoq tumani", "Chust tumani", "Kosonsoy tumani", "Mingbuloq tumani",
        "Namangan tumani", "Norin tumani", "Pop tumani", "Toʻraqoʻrgʻon tumani",
        "Uchqoʻrgʻon tumani", "Uychi tumani", "Yangiqoʻrgʻon tumani",
        "Namangan shahri",
    ],
    # Samarqand viloyati
    "06": [
        "Bulungʻur tumani", "Ishtixon tumani", "Jomboy tumani", "Kattaqoʻrgʻon tumani",
        "Narpay tumani", "Nurobod tumani", "Oqdaryo tumani", "Pastdargʻom tumani",
        "Paxtachi tumani", "Payariq tumani", "Qoʻshrabot tumani", "Samarqand tumani",
        "Toyloq tumani", "Urgut tumani",
        "Samarqand shahri", "Kattaqoʻrgʻon shahri",
    ],
    # Buxoro viloyati
    "07": [
        "Buxoro tumani", "Gʻijduvon tumani", "Jondor tumani", "Kogon tumani",
        "Olot tumani", "Peshku tumani", "Qorakoʻl tumani", "Qorovulbozor tumani",
        "Romitan tumani", "Shofirkon tumani", "Vobkent tumani",
        "Buxoro shahri", "Kogon shahri",
    ],
    # Xorazm viloyati
    "08": [
        "Bogʻot tumani", "Gurlan tumani", "Hazorasp tumani", "Qoʻshkoʻpir tumani",
        "Shovot tumani", "Tuproqqalʼa tumani", "Urganch tumani", "Xiva tumani",
        "Xonqa tumani", "Yangiariq tumani", "Yangibozor tumani",
        "Urganch shahri", "Xiva shahri",
    ],
    # Surxondaryo viloyati
    "09": [
        "Angor tumani", "Bandixon tumani", "Boysun tumani", "Denov tumani",
        "Jarqoʻrgʻon tumani", "Muzrabot tumani", "Oltinsoy tumani", "Qiziriq tumani",
        "Qumqoʻrgʻon tumani", "Sariosiyo tumani", "Sherobod tumani", "Shoʻrchi tumani",
        "Termiz tumani", "Uzun tumani",
        "Termiz shahri",
    ],
    # Qashqadaryo viloyati
    "10": [
        "Chiroqchi tumani", "Dehqonobod tumani", "Gʻuzor tumani", "Kasbi tumani",
        "Kitob tumani", "Koson tumani", "Koʻkdala tumani", "Mirishkor tumani",
        "Muborak tumani", "Nishon tumani", "Qamashi tumani", "Qarshi tumani",
        "Shahrisabz tumani", "Yakkabogʻ tumani",
        "Qarshi shahri", "Shahrisabz shahri",
    ],
    # Jizzax viloyati
    "11": [
        "Arnasoy tumani", "Baxmal tumani", "Doʻstlik tumani", "Forish tumani",
        "Gʻallaorol tumani", "Mirzachoʻl tumani", "Paxtakor tumani", "Sharof Rashidov tumani",
        "Yangiobod tumani", "Zafarobod tumani", "Zarbdor tumani", "Zomin tumani",
        "Jizzax shahri",
    ],
    # Sirdaryo viloyati
    "12": [
        "Boyovut tumani", "Guliston tumani", "Mirzaobod tumani", "Oqoltin tumani",
        "Sardoba tumani", "Sayxunobod tumani", "Sirdaryo tumani", "Xovos tumani",
        "Guliston shahri", "Shirin shahri", "Yangiyer shahri",
    ],
    # Navoiy viloyati
    "13": [
        "Karmana tumani", "Konimex tumani", "Navbahor tumani", "Nurota tumani",
        "Qiziltepa tumani", "Tomdi tumani", "Uchquduq tumani", "Xatirchi tumani",
        "Navoiy shahri", "Zarafshon shahri", "Gʻozgʻon shahri",
    ],
    # Qoraqalpogʻiston Respublikasi
    "14": [
        "Amudaryo tumani", "Beruniy tumani", "Boʻzatov tumani", "Chimboy tumani",
        "Ellikqalʼa tumani", "Kegeyli tumani", "Moʻynoq tumani", "Nukus tumani",
        "Qanlikoʻl tumani", "Qoʻngʻirot tumani", "Qoraoʻzak tumani", "Shumanay tumani",
        "Taxiatosh tumani", "Taxtakoʻpir tumani", "Toʻrtkoʻl tumani", "Xoʻjayli tumani",
        "Nukus shahri",
    ],
}
