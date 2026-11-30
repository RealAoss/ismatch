import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "bench"))

import ismatch  # noqa: E402
from ismatch.cli import main as cli  # noqa: E402
from ismatch.parse import parse_name  # noqa: E402


class SameName(unittest.TestCase):
    def assertSame(self, a, b):
        m = ismatch.compare(a, b)
        self.assertTrue(m.is_match, f"{a!r} vs {b!r} scored {m.score:.2f}\n{m.explain()}")

    def test_arabic_to_latin(self):
        for latin in ("Mohammed", "Muhammad", "Mohamed", "Mohamad", "Mouhamed", "Mo7amed"):
            self.assertSame("محمد", latin)
        self.assertSame("يوسف", "Youssef")
        self.assertSame("خديجة", "Khadidja")
        self.assertSame("عثمان", "Osman")
        self.assertSame("جمال", "Gamal")
        self.assertSame("القذافي", "Gaddafi")

    def test_latin_to_latin(self):
        self.assertSame("Hussein", "Husayn")
        self.assertSame("Hussain", "Hocine")
        self.assertSame("Khaled", "Khalid")
        self.assertSame("Tarek", "Tariq")
        self.assertSame("Rania", "Ranya")

    def test_arabic_spelling_variants(self):
        self.assertSame("أحمد", "احمد")
        self.assertSame("فاطمة", "فاطمه")
        self.assertSame("يحيى", "يحيي")
        self.assertSame("مُحَمَّد", "محمد")
        self.assertSame("عبدالله", "عبد الله")
        self.assertSame("نورالدين", "نور الدين")

    def test_digraph_that_is_two_consonants(self):
        self.assertSame("فتحي", "Fathi")
        self.assertSame("إسحاق", "Ishaq")

    def test_abd_compounds(self):
        for latin in ("Abdulrahman", "Abdul Rahman", "Abd al-Rahman", "Abdel Rahman",
                      "Abderrahmane", "Abdurrahman", "Abd El Rahman"):
            self.assertSame("عبد الرحمن", latin)
            self.assertSame("عبدالرحمن", latin)
        self.assertSame("عبد الله", "Abdullah")
        self.assertSame("Abdallah", "Abdulla")

    def test_article_and_particles(self):
        self.assertSame("Mohammed Al-Hassan", "محمد الحسن")
        self.assertSame("Elsayed", "السيد")
        self.assertSame("Anwar as-Sadat", "أنور السادات")
        self.assertSame("خالد بن الوليد", "Khalid ibn al-Walid")
        self.assertSame("Ben Ali", "Benali")
        self.assertSame("أبو القاسم", "Abulqasim")
        self.assertSame("صلاح الدين", "Salahuddin")

    def test_full_names(self):
        self.assertSame("محمد علي حسن", "Mohamed Ali Hassan")
        self.assertSame("محمد علي حسن", "Hassan, Mohamed Ali")
        self.assertSame("Dr. Ahmed El-Sayed", "أحمد السيد")
        self.assertSame("M. Hassan", "Mohamed Hassan")
        self.assertSame("محمد حسن", "Mohamed Ali Hassan")  # middle name omitted

    def test_hebrew_script(self):
        self.assertSame("מוחמד", "محمد")
        self.assertSame("מוחמד", "Mohammed")
        self.assertSame("ח'אלד", "خالد")
        self.assertSame("חאלד", "Khaled")
        self.assertSame("עבד אל-רחמן", "عبدالرحمن")
        self.assertSame("ג'מאל", "Jamal")


class DifferentName(unittest.TestCase):
    def assertDifferent(self, a, b):
        m = ismatch.compare(a, b)
        self.assertFalse(m.is_match, f"{a!r} vs {b!r} scored {m.score:.2f}\n{m.explain()}")

    def test_known_distinct_names(self):
        self.assertDifferent("حسن", "حسين")
        self.assertDifferent("Hassan", "Hussein")
        self.assertDifferent("حسين", "Hassan")
        self.assertDifferent("חסן", "Hussein")
        self.assertDifferent("محمد", "محمود")
        self.assertDifferent("Mohamed", "Mahmoud")
        self.assertDifferent("Omar", "Amr")
        self.assertDifferent("Khalid", "Khalil")
        self.assertDifferent("Nasser", "Nasr")

    def test_feminine_forms(self):
        self.assertDifferent("منير", "منيرة")
        self.assertDifferent("Samir", "Samira")
        self.assertDifferent("Amin", "Amina")

    def test_compounds(self):
        self.assertDifferent("Abdul Rahman", "Abdul Rahim")
        self.assertDifferent("عبد الله", "عبد الإله")
        self.assertDifferent("صلاح الدين", "نور الدين")

    def test_one_different_part_is_a_different_person(self):
        self.assertDifferent("Mohamed Ali", "Mohamed Hassan")
        self.assertDifferent("Ahmed Mohamed Ali", "Ahmed Mahmoud Ali")
        self.assertDifferent("Omar Hussein Haddad", "Omar Hassan Haddad")
        self.assertDifferent("عمر المختار", "عمر المحتار")

    def test_single_part_is_weak_evidence(self):
        self.assertDifferent("Mohammed", "Mohammed Hassan")


class Api(unittest.TestCase):
    def test_score_range_and_symmetry(self):
        pairs = [("محمد علي", "Ali Mohamed"), ("Fatima", "فاطمة الزهراء"), ("x", "محمد"), ("", "محمد")]
        for a, b in pairs:
            s1, s2 = ismatch.score(a, b), ismatch.score(b, a)
            self.assertTrue(0.0 <= s1 <= 1.0)
            self.assertAlmostEqual(s1, s2, places=6)

    def test_identity(self):
        for name in ("محمد عبد الرحمن الخطيب", "Fatima Zahra", "מוחמד", "Abdulrahman"):
            self.assertAlmostEqual(ismatch.score(name, name), 1.0)

    def test_empty_and_garbage(self):
        self.assertEqual(ismatch.score("", ""), 0.0)
        self.assertEqual(ismatch.score("123 !!!", "محمد"), 0.0)
        self.assertFalse(ismatch.is_match("   ", "Ali"))

    def test_match_object(self):
        m = ismatch.compare("محمد علي", "Ali, Mohamed K.")
        d = m.to_dict()
        self.assertEqual(set(d), {"score", "is_match", "level", "pairs", "unmatched_a", "unmatched_b", "reordered"})
        json.dumps(d)
        self.assertIn("score", m.explain())
        self.assertEqual(bool(m), m.is_match)

    def test_threshold(self):
        self.assertTrue(ismatch.is_match("Hassan", "Hussein", threshold=0.5))
        self.assertFalse(ismatch.is_match("Hassan", "Hussein"))

    def test_keys_are_script_independent(self):
        self.assertEqual(ismatch.keys("محمد"), ("MHMD",))
        self.assertEqual(ismatch.keys("Mohammed"), ("MHMD",))
        self.assertEqual(ismatch.keys("מוחמד"), ("MHMD",))
        self.assertTrue(set(ismatch.keys("عبد الرحمن")) & set(ismatch.keys("Abdurrahman")))

    def test_parse(self):
        toks = parse_name("Dr. Abdul Rahman al-Khatib")
        self.assertEqual([t.forms[0] for t in toks], [("abd", "rahman"), ("khatib",)])
        self.assertEqual(len(parse_name("عبدالرحمن")), 1)
        self.assertEqual(parse_name("A. Hassan")[0].kind, "initial")
        self.assertEqual(parse_name("Abdo")[0].forms[0], ("abdo",))  # a name, not a compound


class IndexAndDedupe(unittest.TestCase):
    NAMES = [
        "محمد علي حسن", "Fatima Zahra", "Yusuf Hasan", "عبد الرحمن الخطيب", "Khalid Mansour",
        "Mohamed Ali Hassan", "Abdulrahman Al-Khatib", "Fatma Zahra", "Hussein Ali", "מוחמד עלי חסן",
    ]

    def test_search(self):
        idx = ismatch.NameIndex(self.NAMES)
        self.assertEqual(len(idx), len(self.NAMES))
        hits = [n for n, _ in idx.search("Muhammad Aly Hasan")]
        self.assertEqual(set(hits), {"محمد علي حسن", "Mohamed Ali Hassan", "מוחמד עלי חסן"})
        self.assertEqual(idx.search("Abd al-Rahman El Khatib")[0][0] in self.NAMES, True)
        self.assertEqual(idx.search("Zzzz Qqqq"), [])
        self.assertEqual(idx.search("Muhammad Aly Hasan", exhaustive=True)[0][1], idx.search("Muhammad Aly Hasan")[0][1])

    def test_search_ids(self):
        idx = ismatch.NameIndex()
        idx.add("خالد منصور", id="rec-7")
        self.assertEqual(idx.search_ids("Khaled Mansur")[0][0], "rec-7")

    def test_dedupe(self):
        clusters = [sorted(self.NAMES[i] for i in g) for g in ismatch.dedupe(self.NAMES)]
        self.assertIn(sorted(["محمد علي حسن", "Mohamed Ali Hassan", "מוחמד עלי חסן"]), clusters)
        self.assertIn(sorted(["عبد الرحمن الخطيب", "Abdulrahman Al-Khatib"]), clusters)
        self.assertIn(sorted(["Fatima Zahra", "Fatma Zahra"]), clusters)
        self.assertEqual(len(clusters), 3)


class Cli(unittest.TestCase):
    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli(list(args))
        return code, out.getvalue()

    def test_compare(self):
        code, out = self.run_cli("compare", "محمد", "Mohammed", "--json")
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["is_match"])
        code, _ = self.run_cli("compare", "Hassan", "Hussein")
        self.assertEqual(code, 1)

    def test_key(self):
        self.assertEqual(self.run_cli("key", "محمد")[1].strip(), "MHMD")

    def test_files(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "people.csv")
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write("id,full_name\n1,محمد علي\n2,Mohamed Aly\n3,Sara Khoury\n")
            code, out = self.run_cli("dedupe", path, "-c", "full_name", "--json")
            self.assertEqual(json.loads(out), [["محمد علي", "Mohamed Aly"]])
            code, out = self.run_cli("search", path, "سارة خوري", "-c", "full_name")
            self.assertEqual(code, 0)
            self.assertIn("Sara Khoury", out)


class Regressions011(unittest.TestCase):
    """Bugs fixed in 0.1.1."""

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = cli(list(args))
            except SystemExit as exc:
                code = exc.code
        return code, out.getvalue(), err.getvalue()

    def write(self, d, name, data, encoding="utf-8"):
        path = os.path.join(d, name)
        with open(path, "wb") as fh:
            fh.write(data.encode(encoding) if isinstance(data, str) else data)
        return path

    def test_joined_particle_inside_longer_name(self):
        self.assertGreaterEqual(ismatch.score("Mohamed Ben Ali", "Mohamed Benali"), 0.99)
        self.assertGreaterEqual(ismatch.score("Zine El Abidine Ben Ali", "Zine El Abidine Benali"), 0.99)
        self.assertGreaterEqual(ismatch.score("Omar bin Laden", "Omar Binladen"), 0.99)
        self.assertTrue(ismatch.is_match("محمد بن علي", "Mohamed Benali"))
        self.assertTrue(ismatch.is_match("Mohamed Abd al-Rahman", "Mohamed Abdelrahman"))
        # the joined reading must not create new false matches
        self.assertFalse(ismatch.is_match("Mohamed Ben Ali", "Mohamed Bennani"))
        self.assertFalse(ismatch.is_match("Mohamed Ben Ali", "Mohamed Ben Salah"))
        self.assertFalse(ismatch.is_match("Mohamed Benali", "Mohamed Ali"))
        self.assertFalse(ismatch.is_match("Mohamed Ben Ali", "Benali"))
        self.assertEqual(ismatch.score("Ben Ali", "Benali"), 1.0)

    def test_dedupe_and_search_find_joined_parts(self):
        for a, b in [("Nour Eddine", "Noureddine"), ("Ben Ali", "Benali"),
                     ("Salah al-Din Ahmed", "Salahuddin Ahmed"),
                     ("Fatima Zahra Idrissi", "Fatimazahra Idrissi"),
                     ("Mohamed Ben Ali", "Mohamed Benali"), ("صلاح الدين", "Salahuddin")]:
            self.assertEqual(ismatch.dedupe([a, b]), [[0, 1]], (a, b))
            self.assertEqual(ismatch.dedupe([b, a]), [[0, 1]], (b, a))
            self.assertEqual([n for n, _ in ismatch.NameIndex([a]).search(b)], [a])
            self.assertEqual([n for n, _ in ismatch.NameIndex([b]).search(a)], [b])

    def test_cli_csv_header_and_columns(self):
        with tempfile.TemporaryDirectory() as d:
            multi = self.write(d, "people.csv", "full_name,city\nMohammed Ali,Cairo\nمحمد علي,Cairo\n")
            code, out, err = self.run_cli("dedupe", multi, "--json")
            self.assertEqual(code, 2)
            self.assertIn("--column", err)
            code, out, _ = self.run_cli("dedupe", multi, "-c", "full_name", "--json")
            self.assertEqual(json.loads(out), [["Mohammed Ali", "محمد علي"]])
            # numeric column: every row, unless --header
            code, out, _ = self.run_cli("search", multi, "full name", "-c", "0", "--json", "-m", "0.99")
            self.assertEqual([h["name"] for h in json.loads(out)], ["full_name"])
            code, out, _ = self.run_cli("search", multi, "full name", "-c", "0", "--header", "--json", "-m", "0.99")
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(out), [])
            code, _, err = self.run_cli("dedupe", multi, "-c", "5")
            self.assertEqual(code, 2)
            self.assertIn("out of range", err)
            code, _, err = self.run_cli("dedupe", multi, "-c", "full_name", "--no-header")
            self.assertEqual(code, 2)
            single = self.write(d, "names.csv", "name\nMohamed Ali\nمحمد علي\n")
            code, out, _ = self.run_cli("dedupe", single, "--header", "--json")
            self.assertEqual(json.loads(out), [["Mohamed Ali", "محمد علي"]])
            txt = self.write(d, "names.txt", "name\nMohamed Ali\n")
            code, out, _ = self.run_cli("search", txt, "name", "--header", "-m", "0.99")
            self.assertEqual(code, 1)

    def test_cli_non_utf8_file(self):
        with tempfile.TemporaryDirectory() as d:
            for name, enc in (("a.txt", "cp1256"), ("b.csv", "cp1256"), ("c.txt", "utf-16")):
                path = self.write(d, name, "محمد علي\nMohamed Aly\n", enc)
                code, out, err = self.run_cli("dedupe", path)
                self.assertEqual(code, 2, name)
                self.assertIn("not UTF-8", err)
                self.assertNotIn("Traceback", err)
            bom = self.write(d, "bom.txt", "﻿محمد علي\nMohamed Aly\n")
            code, out, _ = self.run_cli("dedupe", bom, "--json")
            self.assertEqual(json.loads(out), [["محمد علي", "Mohamed Aly"]])
            code, _, err = self.run_cli("dedupe", os.path.join(d, "missing.txt"))
            self.assertEqual(code, 2)

    def test_none_is_an_empty_name(self):
        self.assertEqual(ismatch.score(None, "Ali"), 0.0)
        self.assertEqual(ismatch.score("Ali", None), 0.0)
        self.assertEqual(ismatch.score(None, None), 0.0)
        self.assertFalse(ismatch.is_match(None, "Ali"))
        self.assertEqual(ismatch.compare(None, "Ali").score, 0.0)

    def test_version(self):
        self.assertEqual(ismatch.__version__, "0.1.3")


class Regressions013(unittest.TestCase):
    def test_vowel_initials_must_agree(self):
        for a, b in [("O. Hassan", "I. Hassan"), ("O. Hassan", "Ibrahim Hassan"),
                     ("I. Hassan", "Omar Hassan")]:
            with self.subTest(a=a, b=b):
                self.assertFalse(ismatch.is_match(a, b))

    def test_vowel_initials_that_still_match(self):
        for a, b in [("O. Hassan", "Omar Hassan"), ("U. Hassan", "Omar Hassan"),
                     ("E. Hassan", "Ibrahim Hassan"), ("A. Hassan", "Ahmed Hassan"),
                     ("ع. حسن", "Omar Hassan"),
                     ("ع. حسن", "Ali Hassan")]:
            with self.subTest(a=a, b=b):
                self.assertTrue(ismatch.is_match(a, b))

    def test_none_in_lists_and_index(self):
        self.assertEqual(ismatch.keys(None), ())
        self.assertEqual(ismatch.dedupe([None, "Mohammed", "محمد"]), [[1, 2]])
        self.assertEqual(ismatch.NameIndex(["Ali", None]).search(None), [])


class Benchmark(unittest.TestCase):
    """Regression guard: quality on the development set must not drop."""

    def test_development_set(self):
        import dataset
        from run import build_pairs, prf

        pos, neg = build_pairs(dataset.GROUPS, dataset.DISTINCT)
        p, r, f = prf([ismatch.score(a, b) for a, b in pos], [ismatch.score(a, b) for a, b in neg],
                      ismatch.DEFAULT_THRESHOLD)
        self.assertGreaterEqual(p, 0.99)
        self.assertGreaterEqual(r, 0.98)


if __name__ == "__main__":
    unittest.main()
