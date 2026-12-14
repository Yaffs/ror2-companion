import unittest
from engine import rank
class Test(unittest.TestCase):
 def test_tier(self):self.assertTrue(all(x[3]=='Green' for x in rank({},'Commando','Green')))
 def test_dlc(self):self.assertFalse(rank({},'Commando','Void'));self.assertTrue(rank({},'Commando','Void',True))
 def test_crit(self):self.assertLess(next(x[0] for x in rank({"Lens-Maker's Glasses":10},'Commando') if x[1]=="Lens-Maker's Glasses"),0)
 def test_engineer(self):self.assertGreater(next(x[0] for x in rank({},'Engineer') if x[1]=='Bustling Fungus'),next(x[0] for x in rank({},'Commando') if x[1]=='Bustling Fungus'))
if __name__=='__main__':unittest.main()
