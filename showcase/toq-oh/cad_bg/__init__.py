"""Green Ressha, in the common train frame."""
import os

# build123d requests parallel Boolean operations independently of BLAS/OMP.
# Honour the single-thread build profile on memory-constrained workstations.
if os.environ.get('OMP_NUM_THREADS') == '1':
    from OCP.OSD import OSD_ThreadPool
    OSD_ThreadPool.DefaultPool_s(1).SetNbDefaultThreadsToLaunch(1)
