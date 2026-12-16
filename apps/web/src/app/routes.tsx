import { Navigate, Outlet, Route, Routes, useLocation } from "react-router";
import { useSession } from "../lib/auth";
import { AppShell } from "../components/AppShell";
import { ChatPage } from "../features/chat/ChatPage";
import { SignInPage, SignUpPage } from "../features/auth/AuthPages";
import { NewProjectPage } from "../features/projects/NewProjectPage";
import { ProjectPage } from "../features/projects/ProjectPage";
import { ComingSoon } from "../components/ComingSoon";
import { ArchivePage } from "../features/archive/ArchivePage";
import { ConnectPage } from "../features/projects/ConnectPage";
import { FamilyPage, PersonPage } from "../features/family/FamilyPages";
import { LifelinePage } from "../features/lifeline/LifelinePage";
import { FamilyGalleryPage } from "../features/family/Gallery";
import { LifeReportPage } from "../features/family/LifeReport";
import { DesignerPage } from "../features/homepage/Designer";
import { HomepagePage } from "../features/homepage/HomepagePage";
import { PostEditorPage } from "../features/homepage/PostEditor";
import { AccountsPage, SharePage } from "../features/homepage/Sharing";
import { LineagePage, LineagesPage } from "../features/lineages/LineagesPage";
import { InterviewPage } from "../features/interview/InterviewPage";
import { MapPage } from "../features/map/MapPage";
import { SearchPage } from "../features/search/SearchPage";
import { CommunitiesPage, CommunityPage, FeedPage } from "../features/forums/Communities";
import { PersonPage as ForumPersonPage, RepliesPage, SavedPage } from "../features/forums/Me";
import { ModToolsPage } from "../features/forums/ModTools";
import { PostPage } from "../features/forums/PostPage";
import {
  DirectoryPage,
  EnquiriesPage,
  EnquiryPage,
  ListingPage,
  MyListingsPage,
} from "../features/connect/Directory";
import { CreditsPage, ModerationPage, ProfilePage } from "../features/connect/Account";
import { StoriesPage } from "../features/stories/StoriesPage";
import { TellPage } from "../features/stories/TellPage";

function RequireAuth() {
  const session = useSession();
  const location = useLocation();
  if (session.isPending) {
    return <p className="p-8 text-muted">Loading…</p>;
  }
  if (session.isError) {
    return <p className="p-8 text-warning">Couldn't reach ArchiveHub. Is the API running?</p>;
  }
  if (!session.data) {
    return <Navigate to="/signin" replace state={{ from: location.pathname }} />;
  }
  return <Outlet />;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/signin" element={<SignInPage />} />
      <Route path="/signup" element={<SignUpPage />} />
      <Route path="/tell/:token" element={<TellPage />} />
      <Route element={<RequireAuth />}>
        <Route element={<AppShell />}>
          <Route index element={<Navigate to="/chat" replace />} />
          <Route path="chat/:chatId?" element={<ChatPage />} />
          <Route path="projects/new" element={<NewProjectPage />} />
          <Route path="projects/:projectId" element={<ProjectPage />} />
          <Route path="search" element={<SearchPage />} />
          <Route path="map" element={<MapPage />} />
          <Route path="forums" element={<FeedPage />} />
          <Route path="forums/communities" element={<CommunitiesPage />} />
          <Route path="forums/saved" element={<SavedPage />} />
          <Route path="forums/replies" element={<RepliesPage />} />
          <Route path="forums/u/:userId" element={<ForumPersonPage />} />
          <Route path="forums/threads/:threadId" element={<PostPage />} />
          <Route path="forums/:slug" element={<CommunityPage />} />
          <Route path="forums/:slug/mod" element={<ModToolsPage />} />
          <Route path="directory" element={<DirectoryPage />} />
          <Route path="directory/mine" element={<MyListingsPage />} />
          <Route path="directory/:listingId" element={<ListingPage />} />
          <Route path="enquiries" element={<EnquiriesPage />} />
          <Route path="enquiries/:enquiryId" element={<EnquiryPage />} />
          <Route path="credits" element={<CreditsPage />} />
          <Route path="moderation" element={<ModerationPage />} />
          <Route path="archive" element={<ArchivePage />} />
          <Route path="projects/:projectId/people" element={<FamilyPage />} />
          <Route path="projects/:projectId/stories" element={<StoriesPage />} />
          <Route path="projects/:projectId/connect" element={<ConnectPage />} />
          <Route path="projects/:projectId/lifeline" element={<LifelinePage />} />
          <Route path="projects/:projectId/gallery" element={<FamilyGalleryPage />} />
          <Route path="projects/:projectId/people/:personId/report" element={<LifeReportPage />} />
          {/* Explaining records is part of the chat now; old links land there. */}
          <Route path="explain" element={<Navigate to="/chat" replace />} />
          <Route path="lineages" element={<LineagesPage />} />
          <Route path="lineages/:type/:id" element={<LineagePage />} />
          <Route path="projects/:projectId/people/:personId" element={<PersonPage />} />
          <Route path="interviews/:interviewId" element={<InterviewPage />} />
          <Route path="homepage" element={<HomepagePage />} />
          <Route path="homepage/posts/:postId" element={<PostEditorPage />} />
          <Route path="homepage/posts/:postId/share" element={<SharePage />} />
          <Route path="homepage/sharing" element={<AccountsPage />} />
          <Route path="homepage/design" element={<DesignerPage />} />
          <Route path="profile" element={<ProfilePage />} />
          <Route path="settings" element={<ComingSoon title="Settings" pkg="a later package" />} />
          <Route path="*" element={<ComingSoon title="Page not found" />} />
        </Route>
      </Route>
    </Routes>
  );
}
