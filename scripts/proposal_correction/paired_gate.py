"""Group-held-out test of a conservative veto on frozen positive calls."""
import pandas as pd
from sklearn.metrics import confusion_matrix, f1_score


def main():
    cases=pd.read_csv('case_results.csv')
    for k in sorted(cases.fold.unique()):
        train=cases[cases.fold!=k]
        cutoff=train.loc[train.truth & train.baseline,'presence'].min()
        val=cases.fold==k
        cases.loc[val,'veto_cutoff']=cutoff
        cases.loc[val,'veto_call']=(cases.loc[val,'baseline'] & (cases.loc[val,'presence']>=cutoff)).astype(int)
    print(confusion_matrix(cases.truth,cases.veto_call).tolist(),f1_score(cases.truth,cases.veto_call))
    cases[['image_uid','fold','veto_cutoff','veto_call']].to_csv('veto_cases.csv',index=False)


if __name__=='__main__':
    main()
