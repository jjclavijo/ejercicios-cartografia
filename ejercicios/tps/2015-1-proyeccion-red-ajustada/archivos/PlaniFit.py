# coding: utf-8

import numpy as np
import pandas as pd

def dist(p1,p2):
    return ((p2.x-p1.x)**2+(p2.y-p1.y)**2)**0.5

def azim(p1,p2):
    apr = np.pi/2 - np.arctan2((p2.y-p1.y),(p2.x-p1.x))
    return apr if apr >= 0 else np.pi*2+apr

class pnt:
    def __init__(self, desig, x=np.nan, y=np.nan):
        self.desig = desig
        self.x = x
        self.y = y

class eqn:
    def __init__(self,p1,p2,magnitud,desvio):
        self.origen = p1
        self.destino = p2
        self.magnitud = magnitud
        self.desvio = desvio
              
class eqn_dist(eqn):
    def deriv(self):
        p1,p2 = self.origen,self.destino
        if np.isnan(p1.x) | np.isnan(p2.x):
            return False
        else:
            return {p1.desig + "x":(p1.x-p2.x)/dist(p1,p2), p1.desig + "y":(p1.y-p2.y)/dist(p1,p2),
                    p2.desig + "x":(p2.x-p1.x)/dist(p1,p2), p2.desig + "y":(p2.y-p1.y)/dist(p1,p2)}
    def peso(self):
        return 1/self.desvio**2
    
    def residuo(self):
        return self.magnitud - dist(self.origen,self.destino)
        
class eqn_dir(eqn):
    def deriv(self):
        p1,p2 = self.origen,self.destino
        if np.isnan(p1.x) | np.isnan(p2.x):
            return False
        else:
            #~ return {p1.desig + "x":(p1.y-p2.y)/dist(p1,p2)**2, p1.desig + "y":(p2.x-p1.x)/dist(p1,p2), 
                    #~ p2.desig + "x":(p2.y-p1.y)/dist(p1,p2)**2, p2.desig + "y":(p1.x-p2.x)/dist(p1,p2),
                    #~ p1.desig+"asol": -1}
            return {p1.desig + "x":(p1.y-p2.y)/dist(p1,p2), p1.desig + "y":(p2.y-p1.y)/dist(p1,p2), 
                    p2.desig + "x":(p2.y-p1.y)/dist(p1,p2), p2.desig + "y":(p1.y-p2.y)/dist(p1,p2),
                    p1.desig+"asol": -1}
    def peso(self):
        return 1/(2*self.desvio**2)
    
    def residuo(self):
        apr = self.magnitud - azim(self.origen,self.destino)
        if apr > np.pi:
            return 2 * np.pi - apr
        elif apr < -np.pi:
            return 2 * np.pi + apr
        else:
            return apr
        
class eqn_azim(eqn):
    def deriv(self):
        p1,p2 = self.origen,self.destino
        if np.isnan(p1.x) | np.isnan(p2.x):
            return False
        else:
            #~ return {p1.desig + "x":(p1.y-p2.y)/dist(p1,p2)**2, p1.desig + "y":(p2.x-p1.x)/dist(p1,p2), 
                    #~ p2.desig + "x":(p2.y-p1.y)/dist(p1,p2)**2, p2.desig + "y":(p1.x-p2.x)/dist(p1,p2)}
            return {p1.desig + "x":(p1.y-p2.y)/dist(p1,p2), p1.desig + "y":(p2.x-p1.x)/dist(p1,p2), 
                    p2.desig + "x":(p2.y-p1.y)/dist(p1,p2), p2.desig + "y":(p1.x-p2.x)/dist(p1,p2)}

    def peso(self):
        return 1/(self.desvio**2)
    
    def residuo(self):
        apr = self.magnitud - azim(self.origen,self.destino)
        if apr > np.pi:
            return 2 * np.pi - apr
        elif apr < -np.pi:
            return 2 * np.pi + apr
        else:
            return apr

class eqnsys:
    def __init__(self):
        self.puntos = []
        self.eqns = []
        self.pfs = []
        
    def add_eqn(self,eqn):
        if eqn.origen not in self.puntos:
            self.puntos.append(eqn.origen)
        if eqn.destino not in self.puntos:
            self.puntos.append(eqn.destino)
        self.eqns.append(eqn)

    def fijar(self,punto):
        self.pfs.append(punto)
            
    def Calcula_A(self): 
        if (np.nan in [pt.x for pt in self.puntos]) or (np.nan in [pt.y for pt in self.puntos]):
            print "NO ESTAN DEFINIDOS LOS PARAMETROS INICIALES"
            return 0
        else:
            df= pd.DataFrame([eqn.deriv() for eqn in self.eqns]).fillna(0)
            df.drop([pt.desig + 'x' for pt in self.pfs] + [pt.desig + 'y' for pt in self.pfs],axis=1,inplace=True)
            return df
    
    def Calcula_P(self):
        return np.diag([eq.peso() for eq in self.eqns])
    
    def Calcula_V(self):
        vs = np.array([eq.residuo() for eq in self.eqns])
        return vs.reshape(len(vs),1)
    
    def atpa(self):
        a = self.Calcula_A()
        p = self.Calcula_P()
        return np.dot(a.transpose(),np.dot(p,a))
    
    def atpl(self):
        a = self.Calcula_A()
        p = self.Calcula_P()
        v = self.Calcula_V()
        return np.dot(a.transpose(),np.dot(p,v))
        
    def ajustes(self):
        return np.dot(np.linalg.inv(self.atpa()),self.atpl())
    
