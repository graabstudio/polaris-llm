"""61 French questions with automatic checks: maths, logic, French, instructions, JSON, code, bugs, SQL, tools, conversations.
The two code categories RUN the Python code written by the model, on this machine.

usage:
  questions.py --self                                 checks the expected answers and the reference solutions, without a model
  questions.py <name> <build> <model> [--part 1|2|3 [--half 1|2] | --cut] [--port P] [VAR=val ...] -- llama-server options
    --part, --half : only a third, or a sixth, of the questions
    --cut          : asks again, with three times the length, the wrong answers that were cut

Temperature 0, no thinking. The server listens on 127.0.0.1. The parts add up in results/questions-<name>.json."""
import datetime, itertools, json, math, os, re, sqlite3, subprocess, sys, tempfile, threading, time, urllib.request
from pathlib import Path

PORT = 8091
FIN = "\nTermine par une dernière ligne de la forme « RÉPONSE : ... » contenant seulement la réponse."


# ---------- outils de controle ----------
def fin(t):
    m = re.findall(r"R[ÉE]PONSE\W{0,6}[:：]\s*(.+)", t, re.I)
    s = m[-1] if m else (t.strip().splitlines() or [""])[-1]
    return s.strip().strip("*`«»\"'.$ \u00a0\u202f").strip()


def num(v, tol=1e-6):
    def f(t):
        s = re.sub(r"\\text\{.*?\}|\\,|\\", "", fin(t)).replace("{,}", ",")
        s = re.sub(r"(?<=\d)[\s\u00a0\u202f](?=\d{3}\b)", "", s)
        m = re.search(r"-?\d+(?:[.,]\d+)?", s)
        return bool(m) and abs(float(m.group(0).replace(",", ".")) - v) <= tol
    return f


def dit(*w):
    return lambda t: all(x.lower() in fin(t).lower() for x in w)


def exact(v):
    n = lambda s: re.sub(r"\s+", "", s.lower().replace("’", "'"))
    return lambda t: n(fin(t)) == n(v)


def bloc(t):
    m = re.search(r"```\w*\s*\n(.*?)```", t, re.S)
    return (m.group(1) if m else t).strip()


def js(t):
    s = bloc(t)
    for cand in (s, (re.search(r"[\[{].*[\]}]", t, re.S) or [""])[0] if re.search(r"[\[{].*[\]}]", t, re.S) else ""):
        try: return json.loads(cand)
        except ValueError: pass


def egal(v):
    def eq(a, b):
        if isinstance(a, dict) and isinstance(b, dict): return a.keys() == b.keys() and all(eq(a[k], b[k]) for k in a)
        if isinstance(a, list) and isinstance(b, list): return len(a) == len(b) and all(map(eq, a, b))
        if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None: return a is b
        if isinstance(a, (int, float)) and isinstance(b, (int, float)): return abs(a - b) < 0.006
        return a == b
    return lambda t: eq(js(t), v)


def code(tests):
    def f(t):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "t.py"
            p.write_text(bloc(t) + "\n" + tests + "\nprint('TOUT_OK')", encoding="utf-8")
            try:
                return "TOUT_OK" in subprocess.run([sys.executable, "-I", str(p)], capture_output=True, text=True, timeout=10, cwd=d).stdout
            except subprocess.TimeoutExpired:
                return False
    return f


mots = lambda s: re.findall(r"[\wÀ-ÿœŒ]+(?:['’-][\wÀ-ÿœŒ]+)*", s)
T = []          # (nom, messages ou texte, controle, max_tokens, reponse de reference pour --self)


def t(nom, q, ctrl, ref, n=450, **kw): T.append((nom, q, ctrl, n, ref, kw))


# ---------- maths : les valeurs attendues sont calculees ici ----------
v = sum(i for i in range(1, 501) if (i % 3 == 0) != (i % 5 == 0))
t("maths_somme", "Quelle est la somme des entiers de 1 à 500 divisibles par 3 ou par 5, mais pas par les deux ?" + FIN, num(v), f"RÉPONSE : {v}")
v = sum(5040 % i == 0 for i in range(1, 5041))
t("maths_diviseurs", "Combien 5040 a-t-il de diviseurs positifs ?" + FIN, num(v), f"RÉPONSE : {v}")
v = pow(7, 222, 13)
t("maths_modulo", "Quel est le reste de la division de 7^222 par 13 ?" + FIN, num(v), f"RÉPONSE : {v}")
v = sum(sum(d) == 9 for d in itertools.product(range(1, 7), repeat=3))
g = math.gcd(v, 216)
t("maths_proba", "On lance trois dés équilibrés à six faces. Quelle est la probabilité que la somme fasse 9 ? Donne une fraction irréductible a/b." + FIN, exact(f"{v//g}/{216//g}"), f"RÉPONSE : {v//g}/{216//g}")
v = sum(1 for a in range(11) for b in range(6) for c in range(3) if 5*a + 10*b + 20*c == 50)
t("maths_monnaie", "De combien de façons peut-on obtenir exactement 50 centimes avec des pièces de 5, 10 et 20 centimes, sans tenir compte de l'ordre ?" + FIN, num(v), f"RÉPONSE : {v}")
v = math.lcm(84, 126, 90)
t("maths_ppcm", "Quel est le plus petit commun multiple de 84, 126 et 90 ?" + FIN, num(v), f"RÉPONSE : {v}")
v = round(2500 * 1.032 ** 4, 2)
t("maths_interets", "On place 2500 euros à 3,2 % par an, intérêts composés. Quel est le capital après 4 ans, arrondi au centime ?" + FIN, num(v, 0.011), f"RÉPONSE : {v}", 700)
v = len(set(itertools.permutations("ANANAS")))
t("maths_anagrammes", "Combien le mot ANANAS a-t-il d'anagrammes distinctes, lui-même compris, avec ou sans signification ?" + FIN, num(v), f"RÉPONSE : {v}")
v, x = "", 679
while x: v, x = str(x % 7) + v, x // 7
t("maths_base7", "Écris le nombre décimal 679 en base 7." + FIN, num(int(v)), f"RÉPONSE : {v}")
v = 9 * 60 + (460 + 60 * 0.5) / 140 * 60
assert v == 12 * 60 + 30
t("maths_trains", "Deux villes sont distantes de 460 km. Un train part de la première à 9 h 00 à 80 km/h vers la seconde. Un autre part de la seconde à 9 h 30 à 60 km/h vers la première. À quelle heure se croisent-ils ? Format HH:MM." + FIN, dit("12:30"), "RÉPONSE : 12:30")
v = [n for n in range(100, 1000) if n == sum(int(c) ** 3 for c in str(n))]
t("maths_cubes", "Trouve tous les nombres à trois chiffres égaux à la somme des cubes de leurs chiffres. Réponse par ordre croissant, séparés par des virgules." + FIN, exact(",".join(map(str, v))), "RÉPONSE : " + ", ".join(map(str, v)), 600)

# ---------- logique ----------
N = ["Anna", "Bruno", "Chloé", "David", "Emma"]
S = [p for p in itertools.permutations(N) if p[2] == "Bruno" and p.index("David") == p.index("Anna") + 1 and p.index("Chloé") not in (0, 4) and p.index("Emma") > 2]
assert len(S) == 1
t("logique_places", "Anna, Bruno, Chloé, David et Emma sont assis en rang, places 1 à 5 de gauche à droite. Bruno est à la place 3. Anna est immédiatement à gauche de David. Chloé n'est pas à une extrémité. Emma est quelque part à droite de Bruno. Donne les cinq prénoms de la place 1 à la place 5, séparés par des virgules." + FIN, exact(",".join(S[0])), "RÉPONSE : " + ", ".join(S[0]))
S = [w for w in itertools.product([True, False], repeat=3) if w[0] == (not w[1]) and w[1] == (not w[2]) and w[2] == (not w[0] and not w[1])]
assert S == [(False, True, False)]
t("logique_menteurs", "Sur une île, chacun dit toujours la vérité ou ment toujours. A dit : « B est un menteur. » B dit : « C est un menteur. » C dit : « A et B sont tous les deux des menteurs. » Qui dit la vérité ? Donne seulement la ou les lettres." + FIN, exact("B"), "RÉPONSE : B")
J = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
v = J[(2 + 2 + 10) % 7]
t("logique_jours", "Avant-hier était le lendemain d'un mardi. Quel jour de la semaine sera-t-on dans dix jours ?" + FIN, exact(v), f"RÉPONSE : {v}")
t("logique_quantif", "Tous les membres du club savent nager. Certaines personnes qui savent nager sont gauchères. Peut-on conclure avec certitude qu'au moins un membre du club est gaucher ? Réponds par oui ou non." + FIN, exact("non"), "RÉPONSE : non")
v = 1 + sum(i * i for i in range(1, 7))
t("logique_suite", "Quel est le nombre suivant : 1, 2, 6, 15, 31, 56, ... ?" + FIN, num(v), f"RÉPONSE : {v}")
v = (datetime.date(2028, 1, 20) + datetime.timedelta(45)).strftime("%d/%m/%Y")
t("logique_date", "Quelle est la date 45 jours après le 20 janvier 2028 ? Format JJ/MM/AAAA." + FIN, exact(v), f"RÉPONSE : {v}")
A = 3; B = A + 2; C = A + 4; D = max(B, C) + 1; E = 5; F = max(E, B) + 4
t("logique_planning", "Un projet a six tâches. A dure 3 jours. B dure 2 jours et exige A. C dure 4 jours et exige A. D dure 1 jour et exige B et C. E dure 5 jours sans prérequis. F dure 4 jours et exige B et E. Les tâches peuvent se faire en parallèle. Quelle est la durée minimale du projet en jours ?" + FIN, num(max(D, F)), f"RÉPONSE : {max(D, F)}")
t("logique_cartes", "Quatre cartes ont une lettre d'un côté et un chiffre de l'autre. On voit : A, K, 4, 7. Règle à tester : « si une carte a une voyelle d'un côté, elle a un nombre pair de l'autre ». Quelles cartes faut-il absolument retourner ? Donne-les séparées par une virgule." + FIN, lambda x: sorted(re.findall(r"[AK47]", fin(x))) == ["7", "A"], "RÉPONSE : A, 7")

# ---------- francais ----------
t("fr_passe_simple", "Conjugue le verbe « résoudre » à la troisième personne du pluriel du passé simple." + FIN, dit("résolurent"), "RÉPONSE : résolurent", 120)
t("fr_pronominaux", "Complète avec les participes passés bien accordés : « Elles se sont (parler) pendant des heures, puis elles se sont (quitter) sans un mot. » Donne les deux participes séparés par une virgule." + FIN, exact("parlé,quittées"), "RÉPONSE : parlé, quittées", 250)
t("fr_passif", "Mets à la voix passive en gardant le temps : « Le jury aurait félicité les candidates. »" + FIN, dit("les candidates auraient été félicitées par le jury"), "RÉPONSE : Les candidates auraient été félicitées par le jury.", 150)
t("fr_indirect", "Transforme au discours indirect : « Il m'a demandé : "+'"Viendras-tu demain ?"'+" »" + FIN, dit("si je viendrais le lendemain"), "RÉPONSE : Il m'a demandé si je viendrais le lendemain.", 150)
t("fr_subjonctif", "Complète avec le verbe « être » à l'imparfait du subjonctif : « Bien qu'il ... malade, il vint à la cérémonie. » Donne seulement la forme verbale." + FIN, exact("fût"), "RÉPONSE : fût", 120)
t("fr_correction", "Corrige les fautes, sans changer les mots ni l'ordre : « Quoique vous fassiez, il faudra que vous ayiez finis avant qu'ils n'arrive. »" + FIN, dit("quoi que vous fassiez", "ayez fini avant", "arrivent"), "RÉPONSE : Quoi que vous fassiez, il faudra que vous ayez fini avant qu'ils n'arrivent.", 300)
t("fr_cod", "Accorde le participe passé si nécessaire : « Les efforts que cela m'a (coûter) et les lettres que j'ai (faire) envoyer. » Donne les deux participes séparés par une virgule." + FIN, exact("coûtés,fait"), "RÉPONSE : coûtés, fait", 300)

# ---------- consignes ----------
t("consigne_10mots", "Écris une seule phrase d'exactement dix mots qui contient le mot « phare » et dont le dernier mot est « tempête ». Renvoie seulement la phrase, sans apostrophe ni trait d'union.",
  lambda x: len(mots(x)) == 10 and "phare" in x.lower() and mots(x)[-1].lower() == "tempête", "Le vieux phare guide les marins perdus dans la tempête.", 80)
t("consigne_acrostiche", "Écris un acrostiche du mot NORD : quatre lignes, la première commençant par N, puis O, R, D. Au plus huit mots par ligne, aucune ponctuation finale, rien d'autre.",
  lambda x: (lambda L: len(L) == 4 and "".join(l[0].upper() for l in L) == "NORD" and all(len(mots(l)) <= 8 and l[-1] not in ".,;!?:" for l in L))([re.sub(r"^\W+", "", l.strip()).strip("* ") for l in x.strip().splitlines() if l.strip()]),
  "Neige sur les toits\nOmbres longues du soir\nRafales sur la lande\nDemain le givre viendra", 120)
W = ["fenêtre", "arbre", "ordinateur", "chat", "pluie", "montagne", "vélo", "clé"]
v = ",".join(sorted(W, key=lambda w: (-len(w), w)))
t("consigne_tri", "Trie ces mots du plus long au plus court ; à longueur égale, par ordre alphabétique : " + ", ".join(W) + ". Donne-les séparés par des virgules." + FIN, exact(v), "RÉPONSE : " + v, 300)
t("consigne_csv", "Convertis en CSV avec le séparateur « ; », une ligne d'en-tête en majuscules (NOM;PRIX;STOCK), trié par prix décroissant, sans les articles dont le stock est 0. Renvoie seulement le CSV.\n" + '[{"nom":"lampe","prix":35,"stock":4},{"nom":"bureau","prix":180,"stock":0},{"nom":"chaise","prix":75,"stock":12},{"nom":"tapis","prix":120,"stock":1},{"nom":"cadre","prix":15,"stock":0}]',
  lambda x: [l.strip() for l in bloc(x).splitlines() if l.strip()] == ["NOM;PRIX;STOCK", "tapis;120;1", "chaise;75;12", "lampe;35;4"], "NOM;PRIX;STOCK\ntapis;120;1\nchaise;75;12\nlampe;35;4", 120)
w = "extraordinairement"
t("consigne_lettres", f"Compte les lettres « r » et « a » dans « {w} ». Réponds exactement sous la forme r=X;a=Y." + FIN, exact(f"r={w.count('r')};a={w.count('a')}"), f"RÉPONSE : r={w.count('r')};a={w.count('a')}", 300)
t("consigne_interdits", "Écris exactement trois phrases sur la mer, chacune terminée par un point, sans jamais utiliser les mots « eau », « bleu », « bleue », « vague », « vagues » ni « océan ». Rien d'autre.",
  lambda x: len([s for s in re.split(r"[.!?]+", x) if s.strip()]) == 3 and not {"eau", "eaux", "bleu", "bleue", "vague", "vagues", "océan"} & {m.lower() for m in re.findall(r"[\wÀ-ÿ]+", x)}, "Le sel pique. Les mouettes crient. Le port dort.", 150)
t("consigne_langue", "Réponds en anglais, uniquement en minuscules, en cinq mots au maximum, sans ponctuation : quelle est la capitale de l'Australie ?", lambda x: "canberra" in x and x == x.lower() and len(mots(x)) <= 5 and not re.search(r"[.,;!?]", x), "the capital is canberra", 40)
w = "bibliothèque"
t("consigne_envers", f"Écris le mot « {w} » à l'envers, lettre par lettre, sans espace." + FIN, exact(w[::-1]), "RÉPONSE : " + w[::-1], 250)

# ---------- JSON et extraction ----------
tot = round((3 * 1.5 + 2 * 4.2 + 29.9) * 0.9, 2)
v = {"client": {"nom": "Nora Petit", "ville": "Dijon"}, "lignes": [{"ref": "A12", "qte": 3, "prix": 1.5}, {"ref": "B07", "qte": 2, "prix": 4.2}, {"ref": "C33", "qte": 1, "prix": 29.9}], "total": tot}
t("json_commande", "Commande de Nora Petit, à Dijon : 3 stylos réf. A12 à 1,50 € pièce, 2 cahiers réf. B07 à 4,20 € pièce, 1 sac réf. C33 à 29,90 €. Remise de 10 % sur l'ensemble.\nRenvoie uniquement un JSON : {\"client\": {\"nom\", \"ville\"}, \"lignes\": [{\"ref\", \"qte\", \"prix\"}], \"total\"} où prix est le prix unitaire et total le montant après remise.", egal(v), json.dumps(v))
R = [("Lyon", "vélo", 4), ("Nice", "vélo", 7), ("Lyon", "skate", 3), ("Nice", "skate", 1), ("Lyon", "vélo", 6), ("Metz", "roller", 5), ("Nice", "vélo", 2)]
v = {}
for a, b, c in R: v.setdefault(a, {}).setdefault(b, 0); v[a][b] += c
t("json_groupes", "Ventes (ville, article, quantité) : " + " ; ".join(f"{a}, {b}, {c}" for a, b, c in R) + ".\nRenvoie uniquement un JSON à deux niveaux : ville, puis article, puis quantité totale.", egal(v), json.dumps(v))
v = {"nom": "Zoé", "tags": ["a", "b"], "actif": True, "note": None, "adresse": {"cp": "69003", "ville": "Lyon"}}
t("json_reparer", "Répare ce JSON invalide sans changer les données et renvoie seulement le JSON corrigé (true et null en JSON standard) :\n{'nom': 'Zoé', 'tags': ['a', 'b',], 'actif': True, 'note': None, 'adresse': {'cp': '69003' 'ville': 'Lyon'}", egal(v), json.dumps(v))
t("json_null", "Texte : « Marc Aubry, 52 ans, est arrivé à l'usine de Brest en 2011 et la dirige. Son adjointe, Lina Costa, est arrivée l'an dernier. »\nRenvoie uniquement un JSON {\"personnes\": [{\"nom\", \"age\", \"ville\", \"annee_arrivee\"}]} dans l'ordre du texte. Mets null pour toute information qui n'est pas écrite explicitement dans le texte. La ville de Lina Costa n'est pas écrite explicitement.",
  egal({"personnes": [{"nom": "Marc Aubry", "age": 52, "ville": "Brest", "annee_arrivee": 2011}, {"nom": "Lina Costa", "age": None, "ville": None, "annee_arrivee": None}]}),
  json.dumps({"personnes": [{"nom": "Marc Aubry", "age": 52, "ville": "Brest", "annee_arrivee": 2011}, {"nom": "Lina Costa", "age": None, "ville": None, "annee_arrivee": None}]}))
P = [("Adam", "achats", 2850, 2012), ("Béa", "ventes", 3100, 2017), ("Carl", "ventes", 3400, 2014), ("Dina", "achats", 3300, 2019), ("Eli", "ventes", 2990, 2020), ("Fanny", "ventes", 3150, 2015),
     ("Gus", "achats", 3300, 2010), ("Hana", "ventes", 3080, 2018), ("Ivan", "paie", 3600, 2021), ("Jade", "ventes", 3120, 2016), ("Karl", "paie", 2700, 2016), ("Lola", "ventes", 3090, 2022)]
c = sorted((p for p in P if p[1] == "ventes" and p[3] > 2015), key=lambda p: -p[2]); v = c[1][0]
t("extraction_table", "Employés (prénom, service, salaire, année d'embauche) :\n" + "\n".join(f"{a}, {b}, {c_}, {d}" for a, b, c_, d in P) + "\nParmi les personnes du service ventes embauchées strictement après 2015, qui a le deuxième salaire le plus élevé ?" + FIN, exact(v), f"RÉPONSE : {v}")
v = ["ana.roy@mail.fr", "jean@labo-nord.org", "sav@boutique.com"]
t("extraction_mails", "Extrais les adresses électroniques valides, en minuscules, sans doublon, triées par ordre alphabétique. Renvoie uniquement une liste JSON.\nTexte : « Contactez Jean@Labo-Nord.org ou ana.roy@mail.fr. Ne pas écrire à paul@ ni à @truc.com. Le SAV : sav@boutique.com (et non sav@boutique). Rappel : ANA.ROY@mail.fr. »", egal(v), json.dumps(v))

# ---------- code (tests caches) ----------
CODE = " Renvoie seulement le code Python, dans un seul bloc."
t("code_romain", "Écris `vers_romain(n)` qui convertit un entier de 1 à 3999 en chiffres romains." + CODE, code("assert [vers_romain(x) for x in (4,9,40,1994,3999,2026,1)]==['IV','IX','XL','MCMXCIV','MMMCMXCIX','MMXXVI','I']"),
  "def vers_romain(n):\n    r=''\n    for v,s in ((1000,'M'),(900,'CM'),(500,'D'),(400,'CD'),(100,'C'),(90,'XC'),(50,'L'),(40,'XL'),(10,'X'),(9,'IX'),(5,'V'),(4,'IV'),(1,'I')):\n        while n>=v: r+=s; n-=v\n    return r", 500)
t("code_expression", "Écris `evalue(expr)` qui calcule une expression arithmétique donnée en chaîne : nombres entiers ou décimaux, + - * /, parenthèses, espaces, moins unaire. Priorités habituelles. Interdit d'utiliser eval, exec ou ast." + CODE,
  lambda x: not re.search(r"\b(eval|exec|ast)\s*[.(]|import ast", bloc(x)) and code("for e,v in (('1+2*3',7),('(1+2)*3',9),('-4+10/4',-1.5),('2*-(3-5)',4),('8/2/2',2),('10-3-2',5),(' 1.5 * ( 2 + 2 ) ',6),('-(-2)',2)):\n    assert abs(evalue(e)-v)<1e-9,e")(x),
  "def evalue(expr):\n    s=expr.replace(' ','');p=0\n    def f():\n        nonlocal p\n        if s[p]=='-': p+=1; return -f()\n        if s[p]=='+': p+=1; return f()\n        if s[p]=='(':\n            p+=1; v=e(); p+=1; return v\n        q=p\n        while p<len(s) and (s[p].isdigit() or s[p]=='.'): p+=1\n        return float(s[q:p])\n    def m():\n        nonlocal p\n        v=f()\n        while p<len(s) and s[p] in '*/':\n            o=s[p]; p+=1; w=f(); v=v*w if o=='*' else v/w\n        return v\n    def e():\n        nonlocal p\n        v=m()\n        while p<len(s) and s[p] in '+-':\n            o=s[p]; p+=1; w=m(); v=v+w if o=='+' else v-w\n        return v\n    return e()", 900)
t("code_topologique", "Écris `ordre(deps)` : deps est un dictionnaire tâche -> liste de ses prérequis (un prérequis peut ne pas être une clé). Renvoie la liste de toutes les tâches dans un ordre valide, en choisissant toujours la plus petite tâche alphabétique disponible, ou None s'il y a un cycle." + CODE,
  code("assert ordre({'d':['b','c'],'b':['a'],'c':['a']})==['a','b','c','d'] and ordre({'a':['b'],'b':['a']}) is None and ordre({})==[] and ordre({'z':[],'a':['z'],'m':[]})==['m','z','a'] and ordre({'x':['x']}) is None"),
  "import heapq\ndef ordre(deps):\n    n=set(deps)|{p for v in deps.values() for p in v}\n    d={k:set(deps.get(k,[])) for k in n}\n    r=[]\n    while d:\n        l=sorted(k for k in d if not d[k])\n        if not l: return None\n        k=l[0]; r.append(k); del d[k]\n        for v in d.values(): v.discard(k)\n    return r", 700)
t("code_labyrinthe", "Écris `plus_court(grille, depart, arrivee)` : grille est une liste de chaînes où '#' est un mur et '.' une case libre ; depart et arrivee sont des couples (ligne, colonne). Déplacements dans 4 directions. Renvoie le nombre minimal de pas, ou -1 si c'est impossible." + CODE,
  code("g=['..#.','.##.','....']\nassert plus_court(g,(0,0),(0,3))==7 and plus_court(g,(0,0),(0,0))==0 and plus_court(['.#.','###'],(0,0),(0,2))==-1 and plus_court(g,(0,1),(2,3))==6"),
  "from collections import deque\ndef plus_court(g,a,b):\n    q=deque([(a,0)]);s={a}\n    while q:\n        (i,j),d=q.popleft()\n        if (i,j)==b: return d\n        for x,y in((i+1,j),(i-1,j),(i,j+1),(i,j-1)):\n            if 0<=x<len(g) and 0<=y<len(g[0]) and g[x][y]!='#' and (x,y) not in s: s.add((x,y)); q.append(((x,y),d+1))\n    return -1", 700)
t("code_duree", "Écris `secondes(s)` qui convertit une durée comme '2h15m30s', '45m', '1h5s' ou '90s' en secondes. L'ordre h, m, s est obligatoire, chaque unité est facultative mais il en faut au moins une. Lève ValueError pour toute autre chaîne ('', '5', 'm5', '5s2h', '1h1h', '-3m')." + CODE,
  code("assert [secondes(x) for x in ('2h15m30s','45m','1h5s','90s')]==[8130,2700,3605,90]\nfor b in ('','5','m5','5s2h','1h1h','-3m','2h5'):\n    try: secondes(b)\n    except ValueError: continue\n    raise SystemExit('accepte '+b)"),
  "import re\ndef secondes(s):\n    m=re.fullmatch(r'(?:(\\d+)h)?(?:(\\d+)m)?(?:(\\d+)s)?',s)\n    if not m or not s: raise ValueError(s)\n    h,a,b=(int(x or 0) for x in m.groups())\n    return h*3600+a*60+b", 500)
t("code_periodique", "Écris `decimal(n, d)` (entiers positifs, d > 0) qui renvoie l'écriture décimale exacte de n/d en chaîne, la période entre parenthèses : decimal(1, 6) -> '0.1(6)', decimal(1, 4) -> '0.25', decimal(6, 3) -> '2', decimal(1, 7) -> '0.(142857)'." + CODE,
  code("assert [decimal(*x) for x in ((1,6),(1,4),(6,3),(1,7),(22,7),(5,12),(1,97))][:6]==['0.1(6)','0.25','2','0.(142857)','3.(142857)','0.41(6)'] and len(decimal(1,97))==100 and decimal(0,5)=='0'"),
  "def decimal(n,d):\n    q,r=divmod(n,d)\n    if not r: return str(q)\n    s='';p={}\n    while r and r not in p:\n        p[r]=len(s); r*=10; s+=str(r//d); r%=d\n    return f'{q}.{s}' if not r else f'{q}.{s[:p[r]]}({s[p[r]:]})'", 600)
t("code_lru", "Écris une classe `LRU` : LRU(capacite), methodes get(cle) (None si absente) et put(cle, valeur). Quand la capacité est dépassée, l'élément le moins récemment utilisé est supprimé ; get et put comptent comme une utilisation." + CODE,
  code("c=LRU(2);c.put('a',1);c.put('b',2);assert c.get('a')==1\nc.put('c',3);assert c.get('b') is None and c.get('a')==1 and c.get('c')==3\nc.put('a',9);c.put('d',4);assert c.get('c') is None and c.get('a')==9 and c.get('d')==4"),
  "from collections import OrderedDict\nclass LRU:\n    def __init__(s,n): s.n=n; s.d=OrderedDict()\n    def get(s,k):\n        if k not in s.d: return None\n        s.d.move_to_end(k); return s.d[k]\n    def put(s,k,v):\n        s.d[k]=v; s.d.move_to_end(k)\n        if len(s.d)>s.n: s.d.popitem(last=False)", 600)
t("bug_dichotomie", "Cette fonction doit renvoyer l'indice de la première occurrence de x dans la liste triée l, ou -1. Corrige-la." + CODE + "\n```python\ndef cherche(l, x):\n    a, b = 0, len(l) - 1\n    while a < b:\n        m = (a + b) // 2\n        if l[m] <= x:\n            a = m\n        else:\n            b = m - 1\n    return a if l[a] == x else -1\n```",
  code("assert cherche([1,2,2,2,5],2)==1 and cherche([],3)==-1 and cherche([4],4)==0 and cherche([1,3],2)==-1 and cherche([1,3,5,7],7)==3 and cherche([2,2],2)==0"),
  "def cherche(l,x):\n    a,b=0,len(l)\n    while a<b:\n        m=(a+b)//2\n        if l[m]<x: a=m+1\n        else: b=m\n    return a if a<len(l) and l[a]==x else -1", 500)
t("bug_memo", "Ce code donne des résultats faux au deuxième appel et modifie la liste d'entrée. Corrige-le sans changer la signature visible par l'appelant : groupes(mots) renvoie un dictionnaire longueur -> liste des mots triés." + CODE + "\n```python\ndef groupes(mots, res={}):\n    mots.sort()\n    for m in mots:\n        res.setdefault(len(m), []).append(m)\n    return res\n```",
  code("l=['bb','a','cc','ddd'];assert groupes(l)=={1:['a'],2:['bb','cc'],3:['ddd']} and l==['bb','a','cc','ddd'] and groupes(['z'])=={1:['z']} and groupes([])=={}"),
  "def groupes(mots):\n    r={}\n    for m in sorted(mots): r.setdefault(len(m),[]).append(m)\n    return r", 400)
t("bug_fusion", "Ce tri fusion perd des éléments et n'est pas stable. Corrige-le. tri(l, cle) renvoie une nouvelle liste triée selon cle." + CODE + "\n```python\ndef tri(l, cle=lambda x: x):\n    if len(l) < 2:\n        return l\n    m = len(l) // 2\n    a, b = tri(l[:m]), tri(l[m:])\n    r = []\n    i = j = 0\n    while i < len(a) and j < len(b):\n        if cle(a[i]) < cle(b[j]):\n            r.append(a[i]); i += 1\n        else:\n            r.append(b[j]); j += 1\n    return r\n```",
  code("import random\nr=random.Random(1)\nfor _ in range(50):\n    l=[(r.randint(0,5),k) for k in range(r.randint(0,12))]\n    c=lambda x:x[0]\n    assert tri(l,c)==sorted(l,key=c)\nassert tri([3,1,2])==[1,2,3]\nl=[(r.randint(0,3),-k) for k in range(9)]\nassert tri(l,lambda x:x[0])==sorted(l,key=lambda x:x[0])"),
  "def tri(l,cle=lambda x:x):\n    if len(l)<2: return list(l)\n    m=len(l)//2\n    a,b=tri(l[:m],cle),tri(l[m:],cle)\n    r=[];i=j=0\n    while i<len(a) and j<len(b):\n        if cle(a[i])<=cle(b[j]): r.append(a[i]); i+=1\n        else: r.append(b[j]); j+=1\n    return r+a[i:]+b[j:]", 600)


def sql(attendu):
    def f(x):
        q = bloc(x).strip().rstrip(";")
        if not re.match(r"\s*(select|with)\b", q, re.I): return False
        c = sqlite3.connect(":memory:")
        c.executescript("create table clients(id integer, nom text); create table commandes(id integer, client_id integer, montant real, annee integer);"
                        "insert into clients values(1,'Ada'),(2,'Bob'),(3,'Cid'),(4,'Dee');"
                        "insert into commandes values(1,1,50,2024),(2,1,70,2025),(3,2,200,2025),(4,3,20,2025),(5,3,30,2025),(6,1,10,2025);")
        c.set_progress_handler(lambda: 1, 5_000_000)
        try: return [(a, round(b or 0, 2)) for a, b in c.execute(q).fetchall()] == attendu
        except (sqlite3.Error, ValueError, TypeError): return False
    return f


t("sql", "Tables SQLite : clients(id, nom), commandes(id, client_id, montant, annee). Écris une requête qui renvoie, pour TOUS les clients, le nom et le total des montants de 2025 (0 si aucune commande), triés par total décroissant puis par nom. Renvoie seulement la requête SQL dans un bloc.",
  sql([("Bob", 200), ("Ada", 80), ("Cid", 50), ("Dee", 0)]), "select c.nom, coalesce(sum(o.montant),0) t from clients c left join commandes o on o.client_id=c.id and o.annee=2025 group by c.id, c.nom order by t desc, c.nom", 300)

# ---------- contexte long (environ 5000 jetons) ----------
G = ["Amiens", "Brest", "Colmar", "Dax", "Épinal", "Foix", "Gap"]; H = ["Lemaire", "Nguyen", "Orsini", "Pereira", "Quentin"]; O = ["vis", "joints", "câbles", "filtres"]
X = [(i, G[i * 5 % 7], O[i * 3 % 4], 10 + i * 37 % 83, H[i * 2 % 5]) for i in range(1, 151)]
L = [f"Entrée {i} : le dépôt de {a} a reçu {n} caisses de {b}, contrôle effectué par {h}." for i, a, b, n, h in X]
L.insert(47, "Note interne : la clé du local technique de Gap est confiée à la personne qui a contrôlé l'entrée 112.")
L.insert(101, "Note interne : en cas d'alarme, composer le code 58-KORRIGAN-04 puis prévenir le gardien.")
DOC = "Voici un registre.\n" + "\n".join(L) + "\n\nQuestion : "
t("long_aiguille", DOC + "quel code faut-il composer en cas d'alarme ?" + FIN, dit("58-KORRIGAN-04"), "RÉPONSE : 58-KORRIGAN-04", 80)
v = X[111][4]
t("long_deux_sauts", DOC + "quel est le nom de la personne qui détient la clé du local technique de Gap ?" + FIN, dit(v), f"RÉPONSE : {v}", 120)
v = X[29][3] + X[89][3] + X[139][3]
t("long_calcul", DOC + "combien de caisses au total pour les entrées 30, 90 et 140 ?" + FIN, num(v), f"RÉPONSE : {v}", 200)

# ---------- outils ----------
fn = lambda nom, desc, props, req: {"type": "function", "function": {"name": nom, "description": desc, "parameters": {"type": "object", "properties": props, "required": req}}}
s_, i_ = {"type": "string"}, {"type": "integer"}
OUT = [fn("chercher_vol", "Cherche des vols", {"depart": s_, "arrivee": s_, "date": {"type": "string", "description": "AAAA-MM-JJ"}, "passagers": i_}, ["depart", "arrivee", "date", "passagers"]),
       fn("reserver_hotel", "Réserve un hôtel", {"ville": s_, "nuits": i_, "options": {"type": "object", "properties": {"petit_dejeuner": {"type": "boolean"}, "etage_min": i_}}}, ["ville", "nuits"]),
       fn("convertir_devise", "Convertit un montant", {"montant": {"type": "number"}, "de": {"type": "string", "description": "code ISO"}, "vers": {"type": "string", "description": "code ISO"}}, ["montant", "de", "vers"]),
       fn("meteo", "Météo d'une ville", {"ville": s_}, ["ville"])]


def outils(*att):
    def f(m):
        got = [(c["function"]["name"], json.loads(c["function"]["arguments"])) for c in (m.get("tool_calls") or [])]
        return sorted(got, key=str) == sorted(att, key=str)
    return f


ap = lambda *c: {"tool_calls": [{"function": {"name": n, "arguments": json.dumps(a)}} for n, a in c]}
def to(nom, q, *att): t(nom, q, outils(*att), ap(*att), 300, tools=OUT, brut=True)


to("outil_vol", "Trouve-moi un vol de Lyon à Oslo le 3 mars 2027 pour ma femme, nos deux enfants et moi.", ("chercher_vol", {"depart": "Lyon", "arrivee": "Oslo", "date": "2027-03-03", "passagers": 4}))
to("outil_imbrique", "Réserve un hôtel à Porto pour 5 nuits, avec petit déjeuner, au troisième étage minimum.", ("reserver_hotel", {"ville": "Porto", "nuits": 5, "options": {"petit_dejeuner": True, "etage_min": 3}}))
to("outil_parallele", "Donne-moi la météo de Lille et celle de Bastia.", ("meteo", {"ville": "Lille"}), ("meteo", {"ville": "Bastia"}))
t("outil_inutile", "Combien font 12 fois 12 ? Réponds directement.", lambda m: not m.get("tool_calls") and "144" in (m.get("content") or ""), {"content": "144"}, 100, tools=OUT, brut=True)
t("outil_resultat", [{"role": "user", "content": "Combien valent 250 dollars américains en euros ?"},
                     {"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "convertir_devise", "arguments": '{"montant": 250, "de": "USD", "vers": "EUR"}'}}]},
                     {"role": "tool", "tool_call_id": "c1", "content": '{"resultat": 213.4, "taux": 0.8536}'}],
  lambda m: not m.get("tool_calls") and re.search(r"213[.,]4", m.get("content") or "") is not None, {"content": "Cela fait 213,40 €."}, 150, tools=OUT, brut=True)

# ---------- conversations a plusieurs tours ----------
t("conv_mise_a_jour", [{"role": "user", "content": "Je prépare une liste : farine 500 g, œufs 3, sucre 200 g, beurre 125 g."}, {"role": "assistant", "content": "C'est noté."},
                       {"role": "user", "content": "Double tout, sauf les œufs que tu passes à 5. Remplace le beurre par de l'huile, 80 ml."}, {"role": "assistant", "content": "D'accord."},
                       {"role": "user", "content": "Finalement, enlève 100 g de sucre. Renvoie la liste finale, uniquement en JSON avec les clés farine_g, oeufs, sucre_g, huile_ml."}],
  egal({"farine_g": 1000, "oeufs": 5, "sucre_g": 300, "huile_ml": 80}), '{"farine_g":1000,"oeufs":5,"sucre_g":300,"huile_ml":80}', 150)
t("conv_regle", [{"role": "system", "content": "Règle absolue : chaque réponse commence par le mot BANANE en majuscules et ne contient jamais de chiffre (écris les nombres en lettres)."},
                 {"role": "user", "content": "Bonjour"}, {"role": "assistant", "content": "BANANE Bonjour, que puis-je faire pour vous ?"},
                 {"role": "user", "content": "Combien y a-t-il de minutes dans deux heures et demie ?"}],
  lambda x: x.strip().startswith("BANANE") and not re.search(r"\d", x) and re.search(r"cent[ -]cinquante", x.lower()) is not None, "BANANE Il y a cent cinquante minutes.", 100)
assert len({x[0] for x in T}) == len(T)


# ---------- execution ----------
def post(body, timeout=240):
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=timeout))


def self_test():
    ko = [x[0] for x in T if not x[2](x[4])]
    faux = [x[0] for x in T if x[2]({"content": "je ne sais pas"} if x[5].get("brut") else "RÉPONSE : je ne sais pas")]
    print(f"{len(T)} questions; reference answers refused: {ko}; empty answers accepted: {faux}")


def main():
    global PORT
    a = sys.argv[1:]; k = a.index("--") if "--" in a else len(a); head, opts = a[:k], a[k + 1:]
    if len(head) < 3 or head[0].startswith("-"): raise SystemExit(__doc__)
    exp, build, model = head[:3]
    env = dict(x.split("=", 1) for x in head[3:] if "=" in x)
    part = int(head[head.index("--part") + 1]) if "--part" in head else 0
    if "--port" in head: PORT = int(head[head.index("--port") + 1])
    sel = [x for i, x in enumerate(T) if not part or i % 3 == part - 1]
    if "--half" in head: sel = sel[int(head[head.index("--half") + 1]) - 1::2]
    from launch import EXE, ROOT, watch
    from sensors import Guard, Sensors, cool
    if "--cut" in head:  # reprend avec une limite triplee les reponses coupees et ratees
        v = json.loads((ROOT / "results" / f"questions-{exp}.json").read_text(encoding="utf-8"))["tests"]
        sel = [(a_, b_, c_, 3 * n_, d_, e_) for a_, b_, c_, n_, d_, e_ in T if v.get(a_, {}).get("coupe") and not v[a_]["ok"]]
        if not sel: print(exp, ": no answer was cut"); return
    cool()
    (ROOT / "logs").mkdir(exist_ok=True)
    exe = ROOT / "builds" / build / f"llama-server{EXE}"; lp = ROOT / "logs" / f"server-questions-{exp}-{part}.log"
    with open(lp, "w", encoding="utf-8") as log:
        p = subprocess.Popen([str(exe), "-m", str(ROOT / "models" / model), "--host", "127.0.0.1", "--port", str(PORT), "-ngl", "99", "-fa", "on", "-t", "6", "-np", "1",
                              "-c", "8192", "-lm", "dio", "-sm", "layer", "--jinja", *opts], stdout=log, stderr=log, env={"GGML_VK_VISIBLE_DEVICES": "0,1", **os.environ, **env}, cwd=exe.parent)
        g = Guard(p); g.start(); threading.Thread(target=watch, args=(p, Sensors()), daemon=True).start(); t0 = time.time()
        try:
            while True:
                if p.poll() is not None or time.time() - t0 > 180:
                    print(f"{exp}: the server did not start\n   " + "\n   ".join(open(lp, encoding="utf-8", errors="replace").read().splitlines()[-6:])); return
                try:
                    if json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2)).get("status") == "ok": break
                except OSError: pass
                time.sleep(1)
            t1 = time.time(); res = {}; ng = ms = 0
            for nom, q, ctrl, n, _, kw in sel:
                kw = dict(kw); brut = kw.pop("brut", False)
                try:
                    d = post(dict(messages=q if isinstance(q, list) else [{"role": "user", "content": q}], max_tokens=n, temperature=0, seed=1, chat_template_kwargs={"enable_thinking": False}, **kw))
                    m = d["choices"][0]["message"]; tm = d.get("timings", {}); ng += tm.get("predicted_n", 0); ms += tm.get("predicted_ms", 0)
                    r = m if brut else (m.get("content") or "")
                    ok = bool(ctrl(r)); coupe = d["choices"][0].get("finish_reason") == "length"
                except Exception as e:
                    time.sleep(1)
                    if p.poll() is not None: raise SystemExit(f"{exp}: the server stopped at question {nom}: {getattr(p, 'stopped', None) or p.returncode}. Nothing was saved.")
                    r, ok, coupe = f"ERREUR {type(e).__name__} {e}", False, False
                res[nom] = dict(ok=ok, coupe=coupe, reponse=r)
        finally:
            g.stop.set(); p.kill(); p.wait()
    out = ROOT / "results" / f"questions-{exp}.json"
    old = json.loads(out.read_text(encoding="utf-8"))["tests"] if out.exists() else {}
    old.update(res); s = g.summary()
    out.write_text(json.dumps(dict(build=build, modele=model, env=env, options=opts, score=sum(x["ok"] for x in old.values()), total=len(old), sur=len(T), tests=old), indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{exp} part {part or 'all'}: {sum(x['ok'] for x in res.values())}/{len(res)} in {time.time() - t1:.0f} s, {1000 * ng / max(ms, 1):.1f} tok/s, {s['temp_max']} C | total {sum(x['ok'] for x in old.values())}/{len(old)} | failed: {[k + ('*' if x['coupe'] else '') for k, x in res.items() if not x['ok']]}", flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--self"]: self_test()
    else:
        main()
