import numpy as np
from scripts.compare_spiking_harder import dataset,validate_vectorized,TASKS

def test_vectorized_matches_scalar_all_candidates_and_recurrence_modes():
    validate_vectorized()

def test_temporal_datasets_balanced_and_common_final_frame():
    for task in TASKS:
        x,y=dataset(task,120,100)
        assert x.shape==(100,72,8)
        assert y.sum()==50
        assert np.all(x[:,-1,:7]==0) and np.all(x[:,-1,7]==1)
        expected=1 if task=='delayed_recall' else 2
        assert np.all(x[:,:,6].sum(axis=1)==expected)

def test_disjoint_random_streams_and_reproducibility():
    for task in TASKS:
        a,y=dataset(task,10011,20)
        b,z=dataset(task,10011,20)
        c,_=dataset(task,20011,20)
        assert np.array_equal(a,b) and np.array_equal(y,z)
        assert not np.array_equal(a,c)
