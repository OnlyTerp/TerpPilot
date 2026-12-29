import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import check


class MenuTest(unittest.TestCase):
    def test_missing_and_broken_translations(self):
        original = ET.parse
        folder = "values-fr"
        file = ""
        change = None
        problem = ""

        def read(path):
            tree = original(path)
            if path.parent.name == folder and change and (path.name == file or problem == "missing translations"):
                change(tree.getroot())
            return tree

        with patch.object(ET, "parse", read), patch("builtins.print"):
            self.assertEqual([], check.check_texts("app"))
            for problem, file, change in [
                ("missing translations", "strings.xml", lambda root: root.clear()),
                ("missing translation bubble_page", "strings_bubble.xml", lambda root: root.remove(root.find("string[@name='bubble_page']"))),
                ("duplicate text", "strings.xml", lambda root: root.append(root.find("string"))),
                ("expected string", "strings.xml", lambda root: setattr(root.find("string"), "tag", "plurals")),
                ("wrong format", "strings_bubble.xml", lambda root: setattr(root.find("string[@name='bubble_page']"), "text", "%1$s")),
                ("wrong format", "strings_bubble.xml", lambda root: setattr(root.find("string[@name='bubble_page']"), "text", "%2$d")),
                ("wrong format", "strings_home.xml", lambda root: root.find("string[@name='home_try_off3']").set("formatted", "true")),
                ("missing one", "strings_lists.xml", lambda root: root.find("plurals").remove(root.find("plurals/item[@quantity='one']"))),
                ("missing many", "strings_lists.xml", lambda root: root.find("plurals").remove(root.find("plurals/item[@quantity='many']"))),
                ("invalid quantity", "strings_lists.xml", lambda root: root.find("plurals/item").set("quantity", "some")),
                ("empty text", "strings_lists.xml", lambda root: setattr(root.find("plurals/item"), "text", " ")),
                ("wrong format", "strings_lists.xml", lambda root: setattr(root.find("plurals/item[@quantity='other']"), "text", "jours")),
            ]:
                with self.subTest(problem=problem):
                    issues = check.check_texts("app")
                    self.assertTrue(any(folder in issue and problem in issue for issue in issues), issues)


if __name__ == "__main__":
    unittest.main()
