package com.trace.catalog.application;

import com.trace.catalog.api.dto.SyncResult;
import com.trace.catalog.api.dto.SyncedRepo;
import com.trace.catalog.infrastructure.persistence.RepositoryCatalogRepository;
import com.trace.github.api.dto.GithubRepo;
import com.trace.github.api.dto.RepoDetails;
import com.trace.github.application.CompleteRepositorySnapshot;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;

class RepositorySyncServiceTest {

    private final RepositoryCatalogRepository catalog = mock(RepositoryCatalogRepository.class);
    private final RepositorySyncService service = new RepositorySyncService(catalog);

    private static GithubRepo repo(long id) {
        GithubRepo r = mock(GithubRepo.class);
        when(r.id()).thenReturn(id);
        when(r.fullName()).thenReturn("o/r" + id);
        return r;
    }

    @Test
    void syncAllUpsertsLinksAndPrunesToTheListedRepos() {
        GithubRepo a = repo(1), b = repo(2);
        when(catalog.upsert(a)).thenReturn(10L);
        when(catalog.upsert(b)).thenReturn(20L);
        when(catalog.removeLinksExcept(7L, List.of(1L, 2L))).thenReturn(3);

        SyncResult result = service.syncAll(
                7L,
                new CompleteRepositorySnapshot(List.of(a, b))
        );

        InOrder inOrder = inOrder(catalog);

        inOrder.verify(catalog).upsert(a);
        inOrder.verify(catalog).linkUser(7L, 10L, a);
        inOrder.verify(catalog).upsert(b);
        inOrder.verify(catalog).linkUser(7L, 20L, b);
        inOrder.verify(catalog).removeLinksExcept(7L, List.of(1L, 2L));
        assertThat(result).isEqualTo(new SyncResult(2, 3));
    }

    @Test
    void syncOneStoresSortedLanguages() {
        GithubRepo r = repo(1);
        when(catalog.upsert(r)).thenReturn(10L);

        SyncedRepo synced = service.syncOne(7L, new RepoDetails(r, Map.of("Java", 100L, "CSS", 5L)));

        verify(catalog).replaceLanguages(10L, List.of("CSS", "Java"));
        assertThat(synced.repositoryId()).isEqualTo(10L);
    }
}
